from fastapi import APIRouter, Request

from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.rag_document.catalog import corpus_catalog
from app.schemas.common import ApiEnvelope
from app.schemas.corpus_catalog import CorpusCatalogOut, catalog_to_out

router = APIRouter(prefix="/corpus", tags=["Corpus"])


@router.get(
    "/catalog",
    response_model=ApiEnvelope[CorpusCatalogOut],
    operation_id="getCorpusCatalog",
)
def get_corpus_catalog(
    request: Request,
    current_user: CurrentUserDep,
) -> ApiEnvelope[CorpusCatalogOut]:
    _ = current_user
    return ApiEnvelope(
        data=catalog_to_out(corpus_catalog()),
        request_id=get_request_id(request),
    )
