"""Academic advisor tools package (Developer 1 & 2 workstreams).

Exposes the ML regression tool and (later) the vector search / knowledge graph tools.
"""

from .ml_tool import predict_performance, train_model

__all__ = ["predict_performance", "train_model"]
