from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile

from app.core.config import get_settings
from app.core.request_context import get_request_id
from app.domains.audio.schemas import TranscriptionOut
from app.domains.audio.transcription import transcribe_user_audio
from app.domains.auth.dependencies import CurrentUserDep
from app.schemas.common import ApiEnvelope

router = APIRouter(tags=["Audio"])


@router.post(
    "/audio/transcriptions",
    response_model=ApiEnvelope[TranscriptionOut],
    operation_id="createAudioTranscription",
)
async def transcribe_audio_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    file: Annotated[UploadFile, File()],
    filename: Annotated[str | None, Form()] = None,
) -> ApiEnvelope[TranscriptionOut]:
    _ = current_user
    max_bytes = get_settings().transcription_max_bytes
    audio = await file.read(max_bytes + 1)
    text = await transcribe_user_audio(
        audio=audio,
        filename=(filename or "").strip() or file.filename or "audio.mp3",
    )
    return ApiEnvelope(
        data=TranscriptionOut(text=text),
        request_id=get_request_id(request),
    )
