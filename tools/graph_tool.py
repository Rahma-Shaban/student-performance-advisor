"""
Student Performance Advisor — Neo4j Knowledge Graph Tool

Connects to a Neo4j database seeded from `artifacts/seed_graph.cypher` and
provides clean query functions for:
  1. Course prerequisites         (Course -[:HAS_PREREQUISITE]-> Course)
  2. Course topics & resources    (Course -[:COVERS_TOPIC]-> Topic -[:HAS_RESOURCE]-> Resource)
  3. Department credit curriculum (Department -[:HAS_REQUIREMENT]-> Requirement -[:INCLUDES]-> Course)

Run standalone test (and seed the graph):
    python tools/graph_tool.py
"""

from __future__ import annotations

import atexit
import json
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, DriverError, Neo4jError, ServiceUnavailable

# ---------------------------------------------------------------------------
# Configuration & Paths
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parents[1]
SEED_CYPHER_PATH = ROOT_DIR / "artifacts" / "seed_graph.cypher"

# Load credentials (NEO4J_URI, NEO4J_USER/NEO4J_USERNAME, NEO4J_PASSWORD, NEO4J_DATABASE)
load_dotenv(ROOT_DIR / ".env")

VALID_DEPARTMENTS = ("CS", "IS", "IT", "AI")

# Shared Neo4j Driver (lazily initialized once and closed automatically on exit)
_driver = None


# ---------------------------------------------------------------------------
# Centralized Connection & Query Helpers
# ---------------------------------------------------------------------------
def _get_database() -> str | None:
    """Return optional NEO4J_DATABASE from .env (None uses the server default)."""
    return os.getenv("NEO4J_DATABASE", "").strip() or None


def _get_driver():
    """Return a shared, verified Neo4j Driver (created once and reused across queries)."""
    global _driver
    if _driver is not None:
        return _driver

    uri = os.getenv("NEO4J_URI", "").strip()
    user = (os.getenv("NEO4J_USER") or os.getenv("NEO4J_USERNAME") or "").strip()
    password = os.getenv("NEO4J_PASSWORD", "").strip()

    if not uri or not user or not password:
        raise ValueError(
            "Missing Neo4j credentials. Set NEO4J_URI, NEO4J_USER "
            "(or NEO4J_USERNAME), and NEO4J_PASSWORD in .env."
        )

    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
    except (AuthError, ServiceUnavailable, DriverError, Neo4jError):
        driver.close()
        raise

    _driver = driver
    return _driver


def close_driver() -> None:
    """Close the shared Neo4j Driver if it is open."""
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


atexit.register(close_driver)


def _neo4j_error(exc: Exception) -> dict:
    """Build a clear error dictionary for known Neo4j and configuration errors."""
    if isinstance(exc, AuthError):
        return {
            "status": "error",
            "message": f"Neo4j authentication failed (check NEO4J_USER and NEO4J_PASSWORD): {exc}",
        }
    if isinstance(exc, ServiceUnavailable):
        return {
            "status": "error",
            "message": f"Could not connect to Neo4j (check NEO4J_URI and database status): {exc}",
        }
    return {"status": "error", "message": str(exc)}


def _run_query(cypher: str, **params) -> tuple[list[dict] | None, dict | None]:
    """Execute a read query in a managed Session and return (records, error)."""
    try:
        driver = _get_driver()
        with driver.session(database=_get_database()) as session:
            result = session.run(cypher, **params)
            return [record.data() for record in result], None
    except (ValueError, AuthError, ServiceUnavailable, DriverError, Neo4jError) as exc:
        return None, _neo4j_error(exc)


def _normalize_course_code(course_code: str) -> str:
    """Normalize course codes like 'ai330' or ' ai 330 ' to 'AI 330'."""
    cleaned = course_code.strip().upper()
    return re.sub(r"^([A-Z]+)\s*(\d+)$", r"\1 \2", cleaned)


# ---------------------------------------------------------------------------
# 1. Seed Helper
# ---------------------------------------------------------------------------
def seed_database(cypher_path: str | Path = SEED_CYPHER_PATH) -> dict:
    """Execute all Cypher statements in `artifacts/seed_graph.cypher` to populate Neo4j.

    Safe to run multiple times without duplicating nodes or relationships
    because the Cypher script uses `IF NOT EXISTS` and `MERGE`.
    """
    path = Path(cypher_path)
    try:
        raw_lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return {"status": "error", "message": f"Seed file not found: {path}"}
    except OSError as exc:
        return {"status": "error", "message": f"Failed to read seed file '{path}': {exc}"}

    # Strip full-line '//' comments while keeping 'https://' URLs intact
    code_only = "\n".join(line for line in raw_lines if not line.strip().startswith("//"))
    statements = [stmt.strip() for stmt in code_only.split(";") if stmt.strip()]

    if not statements:
        return {"status": "error", "message": f"Seed file '{path}' contains no Cypher statements."}

    try:
        driver = _get_driver()
        with driver.session(database=_get_database()) as session:
            for stmt in statements:
                result = session.run(stmt)
                result.consume()
    except (ValueError, AuthError, ServiceUnavailable, DriverError, Neo4jError) as exc:
        return _neo4j_error(exc)

    return {
        "status": "success",
        "statements_executed": len(statements),
        "seed_file": str(path),
    }


# ---------------------------------------------------------------------------
# 2. Query: Course Prerequisites
# ---------------------------------------------------------------------------
def get_course_prerequisites(course_code: str) -> dict:
    """Return a course and its prerequisite courses.

    Graph pattern: (Course)-[:HAS_PREREQUISITE]->(Course)
    """
    if not course_code or not isinstance(course_code, str):
        return {"status": "error", "message": "Please provide a valid course code (e.g., 'AI 330')."}

    code = _normalize_course_code(course_code)
    query = """
    MATCH (c:Course {code: $course_code})
    OPTIONAL MATCH (c)-[:HAS_PREREQUISITE]->(pre:Course)
    WITH c, pre ORDER BY pre.code
    RETURN {
        code: c.code, name_en: c.name_en, name_ar: c.name_ar,
        level: c.level, credits: c.credits
    } AS course,
    [p IN collect(pre) | {
        code: p.code, name_en: p.name_en, name_ar: p.name_ar,
        level: p.level, credits: p.credits
    }] AS prerequisites
    """

    records, error = _run_query(query, course_code=code)
    if error:
        return error
    if not records:
        return {"status": "not_found", "message": f"Course '{code}' was not found in the graph."}

    return {"status": "success", **records[0]}


# ---------------------------------------------------------------------------
# 3. Query: Course Topics & Learning Resources
# ---------------------------------------------------------------------------
def get_course_topics_and_resources(course_code: str) -> dict:
    """Return the topics covered by a course along with their learning resources.

    Graph pattern: (Course)-[:COVERS_TOPIC]->(Topic)-[:HAS_RESOURCE]->(Resource)
    """
    if not course_code or not isinstance(course_code, str):
        return {"status": "error", "message": "Please provide a valid course code (e.g., 'AI 330')."}

    code = _normalize_course_code(course_code)
    query = """
    MATCH (c:Course {code: $course_code})
    OPTIONAL MATCH (c)-[:COVERS_TOPIC]->(t:Topic)
    OPTIONAL MATCH (t)-[:HAS_RESOURCE]->(res:Resource)
    WITH c, t, res ORDER BY t.id, res.id
    WITH c, t,
         [r IN collect(res) | {id: r.id, title: r.title, type: r.type, url: r.url}] AS resources
    ORDER BY t.id
    RETURN {
        code: c.code, name_en: c.name_en, name_ar: c.name_ar
    } AS course,
    collect(CASE WHEN t IS NOT NULL THEN {
        id: t.id, name: t.name, difficulty: t.difficulty, resources: resources
    } END) AS topics
    """

    records, error = _run_query(query, course_code=code)
    if error:
        return error
    if not records:
        return {"status": "not_found", "message": f"Course '{code}' was not found in the graph."}

    return {"status": "success", **records[0]}


# ---------------------------------------------------------------------------
# 4. Query: Department Courses & Credit Requirements
# ---------------------------------------------------------------------------
def get_department_curriculum(department_code: str) -> dict:
    """Return credit requirements and courses for a specific department ('CS', 'IS', 'IT', 'AI').

    Graph pattern: (Department)-[:HAS_REQUIREMENT]->(Requirement)-[:INCLUDES]->(Course)
    """
    if not department_code or not isinstance(department_code, str):
        return {
            "status": "error",
            "message": f"Please provide a valid department code: {', '.join(VALID_DEPARTMENTS)}.",
        }

    dept_code = department_code.strip().upper()
    if dept_code not in VALID_DEPARTMENTS:
        return {
            "status": "error",
            "message": f"Unknown department '{dept_code}'. Choose one of: {', '.join(VALID_DEPARTMENTS)}.",
        }

    query = """
    MATCH (d:Department {code: $dept_code})-[:HAS_REQUIREMENT]->(r:Requirement)
    OPTIONAL MATCH (r)-[:INCLUDES]->(c:Course)
    WITH d, r, c ORDER BY r.id, c.level, c.code
    WITH d, r,
         [course IN collect(c) | {
             code: course.code, name_en: course.name_en, name_ar: course.name_ar,
             level: course.level, credits: course.credits, course_type: course.course_type
         }] AS courses
    ORDER BY r.id
    RETURN {
        code: d.code, name_en: d.name_en, name_ar: d.name_ar,
        total_graduation_credits: d.total_graduation_credits
    } AS department,
    collect({
        id: r.id, name_en: r.name_en, name_ar: r.name_ar,
        total_credits: r.total_credits,
        mandatory_credits: r.mandatory_credits,
        elective_credits: r.elective_credits,
        courses: courses
    }) AS requirements
    """

    records, error = _run_query(query, dept_code=dept_code)
    if error:
        return error
    if not records:
        return {
            "status": "not_found",
            "message": f"Department '{dept_code}' was not found. Make sure the database is seeded.",
        }

    return {"status": "success", **records[0]}


# ---------------------------------------------------------------------------
# Standalone CLI Test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Ensure Arabic text prints cleanly on Windows terminals
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        print("=== 1. Seeding Neo4j Knowledge Graph ===")
        seed_result = seed_database()
        print(json.dumps(seed_result, indent=2, ensure_ascii=False))

        if seed_result.get("status") != "success":
            print("\nStopping test because Neo4j connection/seeding failed.")
            sys.exit(1)

        print("\n=== 2. Prerequisites for AI 330 ===")
        print(json.dumps(get_course_prerequisites("AI 330"), indent=2, ensure_ascii=False))

        print("\n=== 3. Topics & Resources for AI 330 ===")
        print(json.dumps(get_course_topics_and_resources("AI 330"), indent=2, ensure_ascii=False))

        print("\n=== 4. Curriculum & Credit Requirements for AI Department ===")
        dept_result = get_department_curriculum("AI")
        if dept_result.get("status") == "success":
            dept = dept_result["department"]
            print(
                f"Department: {dept['code']} — {dept['name_en']} ({dept['name_ar']}) | "
                f"Total Graduation Credits: {dept['total_graduation_credits']}"
            )
            for req in dept_result["requirements"]:
                print(
                    f"  - {req['name_en']} ({req['id']}): "
                    f"{req['total_credits']} credits "
                    f"({req['mandatory_credits']} mandatory + {req['elective_credits']} elective) | "
                    f"{len(req['courses'])} courses"
                )
                sample = ", ".join(c["code"] for c in req["courses"][:5])
                print(f"    Sample courses: {sample} ...")
        else:
            print(json.dumps(dept_result, indent=2, ensure_ascii=False))
    finally:
        close_driver()
