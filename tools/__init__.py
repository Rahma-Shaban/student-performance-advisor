"""Academic advisor tools package.

Exposes the three Phase 1 tools used by the LangGraph agent:
  1. ML regression tool  (tools/ml_tool.py)
  2. ChromaDB RAG tool   (tools/vector_tool.py)
  3. Neo4j Graph tool    (tools/graph_tool.py)
"""

from .graph_tool import (
    close_driver,
    get_course_prerequisites,
    get_course_topics_and_resources,
    get_department_curriculum,
    seed_database,
)
from .ml_tool import predict_performance, train_model
from .vector_tool import index_documents, search_study_material

__all__ = [
    "train_model",
    "predict_performance",
    "index_documents",
    "search_study_material",
    "seed_database",
    "get_course_prerequisites",
    "get_course_topics_and_resources",
    "get_department_curriculum",
    "close_driver",
]
