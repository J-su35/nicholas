import sys
from datetime import datetime, timezone
from pathlib import Path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))
from models.models import FeatureResult, StandardResponse, ResponseStatus
# -----------------------------------------------------------------------------
# Response Formatting
# -----------------------------------------------------------------------------

class ResponseFormatter:
    """Creates the standardized public response structure."""

    def format_success(
        self,
        *,
        request_id: str,
        result: FeatureResult,
    ) -> StandardResponse:
        return StandardResponse(
            request_id=request_id,
            status=ResponseStatus.SUCCESS,
            feature=result.feature_name,
            answer=result.answer,
            confidence=result.confidence,
            citations=result.citations,
            error_code=None,
            error_message=None,
            created_at=self._utc_now(),
            metadata=result.metadata,
        )

    def format_fallback(
        self,
        *,
        request_id: str,
        result: FeatureResult,
    ) -> StandardResponse:
        return StandardResponse(
            request_id=request_id,
            status=ResponseStatus.FALLBACK,
            feature=result.feature_name,
            answer=result.answer,
            confidence=result.confidence,
            citations=result.citations,
            error_code=None,
            error_message=None,
            created_at=self._utc_now(),
            metadata=result.metadata,
        )

    def format_error(
        self,
        *,
        request_id: str,
        error_code: str,
        error_message: str,
    ) -> StandardResponse:
        return StandardResponse(
            request_id=request_id,
            status=ResponseStatus.ERROR,
            feature=None,
            answer="The request could not be processed.",
            confidence=0.0,
            citations=(),
            error_code=error_code,
            error_message=error_message,
            created_at=self._utc_now(),
            metadata={},
        )

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(timezone.utc).isoformat()

