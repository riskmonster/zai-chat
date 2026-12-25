"""Med-rag knowledge base endpoints: catalog, ingest, stats, search.

Dual-track note: this REST surface is the external/CRUD face (API clients,
ops tooling). The agent-facing canonical interface is the ``medrag`` MCP
module under ``/mcp/medrag`` plus auto-registered ``medrag.*`` local_mcp
tools; both call the same ``app.domains.medrag`` services.
"""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.deps import SessionDep
from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.medrag import retrieval, schemas, service
from app.schemas.common import ApiEnvelope

router = APIRouter(prefix="/medrag", tags=["MedRag"])


@router.get(
    "/documents",
    response_model=ApiEnvelope[list[schemas.MedragDocumentOut]],
    operation_id="listMedragDocuments",
)
async def list_documents(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    discipline: Annotated[str | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    kind: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApiEnvelope[list[schemas.MedragDocumentOut]]:
    documents = await service.list_documents(
        session,
        discipline=discipline,
        status=status,
        kind=kind,
        limit=limit,
        offset=offset,
    )
    return ApiEnvelope(
        data=[schemas.MedragDocumentOut.model_validate(doc) for doc in documents],
        request_id=get_request_id(request),
    )


@router.get(
    "/stats",
    response_model=ApiEnvelope[schemas.MedragStatsOut],
    operation_id="getMedragStats",
)
async def get_stats(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[schemas.MedragStatsOut]:
    stats = await service.corpus_stats(session)
    return ApiEnvelope(
        data=schemas.MedragStatsOut.model_validate(stats),
        request_id=get_request_id(request),
    )


@router.get(
    "/search",
    response_model=ApiEnvelope[list[schemas.MedragSearchHitOut]],
    operation_id="searchMedrag",
)
async def search(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    discipline: Annotated[str | None, Query()] = None,
    lang: Annotated[str | None, Query()] = None,
    kind: Annotated[str | None, Query()] = None,
    title: Annotated[str | None, Query(max_length=200)] = None,
    top_k: Annotated[int, Query(ge=1, le=50)] = retrieval.DEFAULT_TOP_K,
) -> ApiEnvelope[list[schemas.MedragSearchHitOut]]:
    hits = await service.search_chunks(
        session,
        q,
        discipline=discipline,
        lang=lang,
        kind=kind,
        title=title,
        top_k=top_k,
    )
    return ApiEnvelope(
        data=[
            schemas.MedragSearchHitOut(
                chunk_id=hit.chunk.id,
                document_id=hit.chunk.document_id,
                book_title=hit.chunk.book_title,
                discipline=hit.chunk.discipline,
                lang=hit.chunk.lang,
                kind=hit.chunk.kind,
                parent_path=hit.chunk.parent_path,
                page_no=hit.chunk.page_no,
                citation=hit.chunk.citation(),
                score=round(hit.score, 4),
                content=hit.chunk.content,
            )
            for hit in hits
        ],
        request_id=get_request_id(request),
    )


@router.post(
    "/ingest",
    response_model=ApiEnvelope[dict[str, object]],
    operation_id="triggerMedragIngest",
)
async def trigger_ingest(
    request: Request,
    current_user: CurrentUserDep,
) -> ApiEnvelope[dict[str, object]]:
    from app.domains.medrag.jobs import enqueue_medrag_ingest

    await enqueue_medrag_ingest()
    return ApiEnvelope(
        data={"enqueued": True},
        request_id=get_request_id(request),
    )
