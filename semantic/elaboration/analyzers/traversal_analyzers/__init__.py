from .branching import BranchAnalyzer
from .binding import BindingAnalyzer

TRAVERSAL_ANALYZERS = (
    BranchAnalyzer,
    BindingAnalyzer,
)
