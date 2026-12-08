
import atexit
import json
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError, ServiceUnavailable

try:
    import certifi
except ImportError:
    certifi = None

ROOT_DIR = Path(__file__).resolve().parents[1]
SEED_CYPHER_PATH = ROOT_DIR / "artifacts" / "seed_graph.cypher"
load_dotenv(ROOT_DIR / ".env")
if certifi is not None:
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())

VALID_DEPARTMENTS = ("CS", "IS", "IT", "AI")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "").strip() or None

_driver = None


def get_driver():
    """Create and verify one shared Neo4j driver on first use."""
    global _driver
    if _driver is not None:
        return _driver

    uri = os.getenv("NEO4J_URI", "").strip()
    user = (os.getenv("NEO4J_USER") or os.getenv("NEO4J_USERNAME") or "").strip()
    password = os.getenv("NEO4J_PASSWORD", "").strip()
    if not uri or not user or not password:
        raise ValueError("Missing NEO4J_URI, NEO4J_USER (or NEO4J_USERNAME), or NEO4J_PASSWORD in .env.")

    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
    except Exception:
        driver.close()
        raise

    _driver = driver
    return _driver


def close_driver():
    """Close the shared Neo4j driver when the program exits."""
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


atexit.register(close_driver)


def run_query(query, params=None):
    """Run a Cypher query and return a list of row dicts, or an error dict."""
    try:
        with get_driver().session(database=NEO4J_DATABASE) as session:
            return [record.data() for record in session.run(query, params or {})]
    except (ValueError, ServiceUnavailable, Neo4jError) as e:
        return {"status": "error", "message": f"Neo4j error: {e}"}
    except Exception as e:
        return {"status": "error", "message": f"Unexpected error: {e}"}


def normalize_course_code(course_code):
    """Turn inputs like 'ai330' or ' ai 330 ' into 'AI 330'."""
    return re.sub(r"^([A-Z]+)\s*(\d+)$", r"\1 \2", course_code.strip().upper())


def seed_database(cypher_path=SEED_CYPHER_PATH):
    """Populate Neo4j using the seed Cypher file."""

    path = Path(cypher_path)

    try:
        code = path.read_text(encoding="utf-8")
    except OSError as e:
        return {
            "status": "error",
            "message": f"Could not read seed file '{path}': {e}"
        }

    lines = code.splitlines()
    lines = [line for line in lines if not line.strip().startswith("//")]
    code = "\n".join(lines)

    statements = [stmt.strip() for stmt in code.split(";") if stmt.strip()]

    if not statements:
        return {
            "status": "error",
            "message": f"Seed file '{path}' contains no Cypher statements."
        }

    try:
        with get_driver().session(database=NEO4J_DATABASE) as session:
            for statement in statements:
                session.run(statement).consume()

    except (ValueError, ServiceUnavailable, Neo4jError) as e:
        return {
            "status": "error",
            "message": f"Neo4j seeding error: {e}"
        }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected seeding error: {e}"
        }

    return {
        "status": "success",
        "statements_executed": len(statements),
        "seed_file": str(path)
    }


# Match a course by exact code first, then exact English/Arabic name, then partial name
MATCH_COURSE = """
MATCH (c:Course)
WHERE c.code = $code
   OR toLower(c.name_en) = toLower($raw)
   OR c.name_ar = $raw
   OR toLower(c.name_en) CONTAINS toLower($raw)
   OR c.name_ar CONTAINS $raw
WITH c
ORDER BY CASE
    WHEN c.code = $code THEN 0
    WHEN toLower(c.name_en) = toLower($raw) OR c.name_ar = $raw THEN 1
    ELSE 2
END, size(c.name_en)
LIMIT 1
"""


def get_course_prerequisites(course_code):
    """Return a course, its department(s), and its prerequisite courses (by code or name)."""
    if not isinstance(course_code, str) or not course_code.strip():
        return {"status": "error", "message": "Please provide a valid course code or name (e.g., 'AI 330' or 'Machine Learning')."}

    raw = course_code.strip()
    code = normalize_course_code(raw)
    query = MATCH_COURSE + """
    OPTIONAL MATCH (c)-[:HAS_PREREQUISITE]->(pre:Course)
    OPTIONAL MATCH (d:Department)-[:HAS_REQUIREMENT]->(:Requirement)-[:INCLUDES]->(c)
    RETURN c {.code, .name_en, .name_ar, .level, .credits} AS course,
           pre {.code, .name_en, .name_ar, .level, .credits} AS prereq,
           d.code AS dept
    ORDER BY pre.code, d.code
    """
    rows = run_query(query, {"code": code, "raw": raw})
    if isinstance(rows, dict):
        return rows
    if not rows:
        return {"status": "not_found", "message": f"Course '{raw}' was not found in the graph."}

    prereqs = []
    departments = []
    for row in rows:
        if row["prereq"] and row["prereq"] not in prereqs:
            prereqs.append(row["prereq"])
        if row["dept"] and row["dept"] not in departments:
            departments.append(row["dept"])

    return {
        "status": "success",
        "course": rows[0]["course"],
        "departments": departments,
        "prerequisites": prereqs,
    }


def get_course_topics_and_resources(course_code):
    """Return topics and learning resources linked to a course (by code or name)."""
    if not isinstance(course_code, str) or not course_code.strip():
        return {"status": "error", "message": "Please provide a valid course code or name (e.g., 'AI 330' or 'Machine Learning')."}

    raw = course_code.strip()
    code = normalize_course_code(raw)
    query = MATCH_COURSE + """
    OPTIONAL MATCH (c)-[:COVERS_TOPIC]->(t:Topic)
    OPTIONAL MATCH (t)-[:HAS_RESOURCE]->(r:Resource)
    RETURN c {.code, .name_en, .name_ar} AS course,
           t {.id, .name, .difficulty} AS topic,
           r {.id, .title, .type, .url} AS resource
    ORDER BY t.id, r.id
    """
    rows = run_query(query, {"code": code, "raw": raw})
    if isinstance(rows, dict):
        return rows
    if not rows:
        return {"status": "not_found", "message": f"Course '{raw}' was not found in the graph."}

    topics = {}
    for row in rows:
        topic = row["topic"]
        if not topic:
            continue
        tid = topic["id"]
        if tid not in topics:
            topics[tid] = {**topic, "resources": []}
        res = row["resource"]
        if res and res not in topics[tid]["resources"]:
            topics[tid]["resources"].append(res)

    return {"status": "success", "course": rows[0]["course"], "topics": list(topics.values())}


def get_department_curriculum(department_code):
    """Return credit requirements and courses for a department ('CS', 'IS', 'IT', 'AI')."""
    if not isinstance(department_code, str) or not department_code.strip():
        return {"status": "error", "message": f"Please provide a valid department code: {', '.join(VALID_DEPARTMENTS)}."}

    dept_code = department_code.strip().upper()
    if dept_code not in VALID_DEPARTMENTS:
        return {"status": "error", "message": f"Unknown department '{dept_code}'. Choose one of: {', '.join(VALID_DEPARTMENTS)}."}

    query = """
    MATCH (d:Department {code: $dept_code})-[:HAS_REQUIREMENT]->(r:Requirement)
    OPTIONAL MATCH (r)-[:INCLUDES]->(c:Course)
    RETURN d {.code, .name_en, .name_ar, .total_graduation_credits} AS department,
           r {.id, .name_en, .name_ar, .total_credits, .mandatory_credits, .elective_credits} AS req,
           c {.code, .name_en, .name_ar, .level, .credits, .course_type} AS course
    ORDER BY r.id, c.level, c.code
    """
    rows = run_query(query, {"dept_code": dept_code})
    if isinstance(rows, dict):
        return rows
    if not rows:
        return {"status": "not_found", "message": f"Department '{dept_code}' was not found. Make sure the database is seeded."}

    requirements = {}
    for row in rows:
        req = row["req"]
        rid = req["id"]
        if rid not in requirements:
            requirements[rid] = {**req, "courses": []}
        course = row["course"]
        if course and course not in requirements[rid]["courses"]:
            requirements[rid]["courses"].append(course)

    return {"status": "success", "department": rows[0]["department"], "requirements": list(requirements.values())}


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        print("1. Seed:", json.dumps(seed_database(), indent=2, ensure_ascii=False))
        print("2. Prerequisites (AI 330):", json.dumps(get_course_prerequisites("AI 330"), indent=2, ensure_ascii=False))
        print("3. Topics & Resources (AI 330):", json.dumps(get_course_topics_and_resources("AI 330"), indent=2, ensure_ascii=False))

        dept = get_department_curriculum("AI")
        if dept["status"] == "success":
            summary = {
                "department": dept["department"],
                "requirements": [
                    {**{k: r[k] for k in ("id", "name_en", "total_credits")}, "course_count": len(r["courses"])}
                    for r in dept["requirements"]
                ],
            }
            print("4. Department Curriculum (AI):", json.dumps(summary, indent=2, ensure_ascii=False))
        else:
            print("4. Department Curriculum (AI):", json.dumps(dept, indent=2, ensure_ascii=False))
    finally:
        close_driver()
