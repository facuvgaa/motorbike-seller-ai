from hitl.application.commands.command import ReviewBitacoraEntryCommand
from hitl.application.use_case.mapper import map_to_bitacora_entry
from hitl.domain.models.bitacora_model import BitacoraEntry
from hitl.domain.ports.lead_source_port import LeadSourcePort
from hitl.domain.ports.presigned_url_port import PresignedUrlPort


class ReviewBitacoraEntryUseCase:
    def __init__(
        self,
        lead_source: LeadSourcePort,
        presigner: PresignedUrlPort,
        presigned_ttl_seconds: int = 600,
    ) -> None:
        self._lead_source = lead_source
        self._presigner = presigner
        self._ttl = presigned_ttl_seconds

    async def execute(self, command: ReviewBitacoraEntryCommand) -> BitacoraEntry:
        updated_lead = await self._lead_source.review_lead(
            code=command.code,
            decision=command.decision,
            reviewed_by=command.reviewed_by,
            human_notes=command.human_notes,
        )
        doc_s3 = updated_lead.get("documentS3Url")
        presigned = (
            await self._presigner.generate_url(doc_s3, self._ttl)
            if doc_s3
            else None
        )
        return map_to_bitacora_entry(lead=updated_lead, presigned_url=presigned)
