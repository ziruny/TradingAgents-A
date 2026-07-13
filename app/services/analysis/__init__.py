"""Analysis service subpackage.

This package contains utilities split out from the monolithic analysis_service.py
without changing the public API of AnalysisService.
"""

from .technical_analysis_service import TechnicalAnalysisService

__all__ = [
    'TechnicalAnalysisService',
]

