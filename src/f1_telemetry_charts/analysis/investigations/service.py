"""Stale-safe Investigation lifecycle and inspection operations."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from functools import wraps
from typing import Literal, Protocol

from pydantic import ValidationError

from .models import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    Actor,
    AnnotationRecord,
    AnnotationRevision,
    AuthorityReference,
    HypothesisRecord,
    HypothesisRevision,
    IntegrityIssue,
    IntegrityReport,
    InvestigationAuditEntry,
    InvestigationCollectionPage,
    InvestigationIndex,
    InvestigationIndexEntry,
    InvestigationPage,
    InvestigationRecord,
    InvestigationSummary,
    MutationResult,
    MutationToken,
    QuestionContent,
    QuestionRevision,
    RepairPreview,
)
from .persistence import (
    InvestigationConflictError,
    InvestigationError,
    InvestigationNotFoundError,
    InvestigationStore,
    _updated_index,
)
from .serialization import opaque_id, question_fingerprint, record_fingerprint


class AuthorityResolver(Protocol):
    def validate_reference(self, reference: AuthorityReference, analysis_id: str) -> bool: ...

    def dependent_investigations(
        self, object_kind: Literal["session", "chart"], object_id: str, analysis_id: str
    ) -> tuple[str, ...]: ...


class RejectingAuthorityResolver:
    def validate_reference(self, reference: AuthorityReference, analysis_id: str) -> bool:
        return False

    def dependent_investigations(
        self, object_kind: Literal["session", "chart"], object_id: str, analysis_id: str
    ) -> tuple[str, ...]:
        return ()


_KEEP_FOCUS = object()


def _serialized_mutation(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self.store.mutation_lock():
            return method(self, *args, **kwargs)

    return wrapped


class InvestigationService:
    def __init__(
        self,
        analysis_root,
        *,
        store: InvestigationStore | None = None,
        authority_resolver: AuthorityResolver | None = None,
        clock: Callable[[], datetime] | None = None,
    ):
        self.store = store or InvestigationStore(analysis_root)
        self.authority_resolver = authority_resolver or RejectingAuthorityResolver()
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def list(
        self,
        *,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> InvestigationPage:
        page_limit = _page_limit(limit)
        index = self.store.load_index()
        integrity = self.inspect_integrity()
        conflicted = {
            issue.investigation_id
            for issue in integrity.issues
            if issue.investigation_id is not None
        }
        summaries: list[InvestigationSummary] = []
        for entry in sorted(index.entries, key=lambda item: item.investigation_id):
            if cursor is not None and entry.investigation_id <= cursor:
                continue
            try:
                record = self.store.load_record(
                    entry.investigation_id,
                    index=index,
                    require_consistent_entry=False,
                )
            except InvestigationError:
                summaries.append(
                    InvestigationSummary(
                        investigation_id=entry.investigation_id,
                        title="Unavailable Investigation",
                        lifecycle="draft",
                        current_question_revision_id=None,
                        current_question_text=None,
                        updated_at=datetime.fromtimestamp(0, timezone.utc),
                        record_revision=entry.record_revision,
                        record_fingerprint=entry.record_fingerprint,
                        integrity_status="conflict",
                        hypothesis_count=0,
                        annotation_count=0,
                        active_authority_reference_count=0,
                    )
                )
                continue
            if not include_archived and record.lifecycle == "archived":
                continue
            summaries.append(self._summary(record, entry.investigation_id in conflicted))
        page_items = summaries[:page_limit]
        next_cursor = page_items[-1].investigation_id if len(summaries) > page_limit else None
        return InvestigationPage(
            items=tuple(page_items),
            next_cursor=next_cursor,
            focused_investigation_id=index.focused_investigation_id,
            index_revision=index.index_revision,
            index_fingerprint=index.index_fingerprint,
        )

    def inspect(self, investigation_id: str) -> InvestigationRecord:
        return self.store.load_record(investigation_id)

    def inspect_summary(self, investigation_id: str) -> InvestigationSummary:
        record = self.store.load_record(investigation_id)
        conflicts = {
            issue.investigation_id
            for issue in self.inspect_integrity().issues
            if issue.investigation_id is not None
        }
        return self._summary(record, investigation_id in conflicts)

    def collection_page(
        self,
        investigation_id: str,
        collection: Literal[
            "question_revisions", "hypotheses", "annotations", "authority_references"
        ],
        *,
        cursor: str | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> InvestigationCollectionPage:
        record = self.store.load_record(investigation_id)
        page_limit = _page_limit(limit)
        values = list(getattr(record, collection))
        id_field = {
            "question_revisions": "question_revision_id",
            "hypotheses": "hypothesis_id",
            "annotations": "annotation_id",
            "authority_references": "authority_reference_id",
        }[collection]
        values.sort(key=lambda item: getattr(item, id_field))
        if cursor is not None:
            values = [item for item in values if getattr(item, id_field) > cursor]
        page = values[:page_limit]
        serialized: list[dict] = []
        for item in page:
            if collection == "hypotheses":
                current = _item_by_id(
                    item.revisions,
                    "hypothesis_revision_id",
                    item.current_revision_id,
                    "Hypothesis revision",
                )
                serialized.append(
                    {
                        "hypothesis_id": item.hypothesis_id,
                        "lifecycle": item.lifecycle,
                        "current_revision": current.model_dump(mode="json"),
                        "revision_count": len(item.revisions),
                    }
                )
            elif collection == "annotations":
                current = _item_by_id(
                    item.revisions,
                    "annotation_revision_id",
                    item.current_revision_id,
                    "Annotation revision",
                )
                serialized.append(
                    {
                        "annotation_id": item.annotation_id,
                        "lifecycle": item.lifecycle,
                        "target_kind": item.target_kind,
                        "target_id": item.target_id,
                        "current_revision": current.model_dump(mode="json"),
                        "revision_count": len(item.revisions),
                    }
                )
            else:
                serialized.append(item.model_dump(mode="json"))
        return InvestigationCollectionPage(
            items=tuple(serialized),
            next_cursor=getattr(page[-1], id_field) if len(values) > page_limit else None,
            record_revision=record.record_revision,
            record_fingerprint=record.record_fingerprint,
        )

    def inspect_integrity(self) -> IntegrityReport:
        report = self.store.inspect_integrity()
        if report.status == "unsupported":
            return report
        issues = list(report.issues)
        try:
            index = self.store.load_index()
            identity = self.store.analysis_identity()
        except InvestigationError:
            return report
        for entry in index.entries:
            try:
                record = self.store.load_record(
                    entry.investigation_id,
                    index=index,
                    require_consistent_entry=False,
                )
            except InvestigationError:
                continue
            for revision in record.question_revisions:
                for session in revision.content.sessions:
                    if session.session_id not in identity.session_ids:
                        issues.append(
                            IntegrityIssue(
                                code="broken_reference",
                                investigation_id=record.investigation_id,
                                detail=(
                                    f"Question revision {revision.question_revision_id} "
                                    f"references missing session {session.session_id}."
                                ),
                            )
                        )
            for reference in record.authority_references:
                if reference.attachment_state != "active":
                    continue
                if not self.authority_resolver.validate_reference(
                    reference, record.analysis_id
                ):
                    issues.append(
                        IntegrityIssue(
                            code="broken_reference",
                            investigation_id=record.investigation_id,
                            relative_path=reference.relative_path,
                            detail=(
                                f"Authority reference {reference.authority_reference_id} "
                                "does not resolve to its exact target."
                            ),
                        )
                    )
        issues.sort(key=lambda item: (item.code, item.investigation_id or "", item.detail))
        return report.model_copy(
            update={"status": "conflict" if issues else "valid", "issues": tuple(issues)}
        )

    @_serialized_mutation
    def create(
        self,
        *,
        title: str,
        actor: Actor,
        expected_index_revision: int,
        expected_index_fingerprint: str,
        question: QuestionContent | None = None,
        question_reason: str = "Initial question",
    ) -> MutationResult:
        if actor.kind != "human":
            raise InvestigationError("Investigations may only be created by a human")
        index = self.store.load_index()
        self.store.assert_index_token(
            index, expected_index_revision, expected_index_fingerprint
        )
        identity = self.store.analysis_identity()
        now = self._now()
        investigation_id = opaque_id("inv")
        question_revisions: tuple[QuestionRevision, ...] = ()
        current_question_revision_id = None
        if question is not None:
            self._validate_question(question)
            try:
                revision = QuestionRevision(
                    question_revision_id=opaque_id("qrev"),
                    revision_number=1,
                    author=actor,
                    created_at=now,
                    revision_reason=question_reason,
                    content=question,
                    question_fingerprint=question_fingerprint(question),
                )
            except ValidationError as exc:
                raise InvestigationError(str(exc)) from exc
            question_revisions = (revision,)
            current_question_revision_id = revision.question_revision_id
        audit = InvestigationAuditEntry(
            audit_event_id=opaque_id("audit"),
            record_revision=1,
            event_kind="investigation_created",
            actor=actor,
            timestamp=now,
            target_kind="investigation",
            target_id=investigation_id,
            before_record_fingerprint=None,
            after_record_fingerprint="0" * 64,
            reason=question_reason,
        )
        payload = {
            "investigation_id": investigation_id,
            "analysis_id": identity.analysis_id,
            "title": title,
            "lifecycle": "draft",
            "archived_from_lifecycle": None,
            "created_at": now,
            "created_by": actor,
            "updated_at": now,
            "updated_by": actor,
            "current_question_revision_id": current_question_revision_id,
            "question_revisions": question_revisions,
            "hypotheses": (),
            "annotations": (),
            "authority_references": (),
            "audit_entries": (audit,),
            "record_revision": 1,
            "record_fingerprint": "0" * 64,
        }
        try:
            record = _finalize_record(payload)
        except ValidationError as exc:
            raise InvestigationError(str(exc)) from exc
        self.store.write_new_record(record)
        entry = InvestigationIndexEntry(
            investigation_id=record.investigation_id,
            record_path=self.store.relative_record_path(record.investigation_id),
            record_schema_version=record.schema_version,
            record_revision=record.record_revision,
            record_fingerprint=record.record_fingerprint,
        )
        updated_index = _updated_index(
            index, entries=[*index.entries, entry], focused_id=index.focused_investigation_id
        )
        self.store.write_index(updated_index)
        return _mutation_result(record, updated_index, "inspect")

    def focus(
        self,
        investigation_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        reason: str = "Investigation selected for Workbench focus",
    ) -> MutationResult:
        _require_human_actor(actor)
        index = self.store.load_index()
        if index.focused_investigation_id == investigation_id:
            raise InvestigationError("Investigation is already focused")
        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="focus_changed",
            target_kind="investigation",
            target_id=investigation_id,
            reason=reason,
            mutate=lambda record: {},
            focused_id=investigation_id,
        )

    def add_question_revision(
        self,
        investigation_id: str,
        *,
        content: QuestionContent,
        actor: Actor,
        token: MutationToken,
        revision_reason: str,
        parent_question_revision_id: str | None = None,
    ) -> MutationResult:
        if actor.kind != "human":
            raise InvestigationError("Questions may only be revised by a human")
        self._validate_question(content)
        revision_id = opaque_id("qrev")

        def mutate(record: InvestigationRecord) -> dict:
            parent = parent_question_revision_id or record.current_question_revision_id
            if record.question_revisions and parent is None:
                raise InvestigationError("A new Question revision requires a parent")
            if parent is not None and parent not in {
                item.question_revision_id for item in record.question_revisions
            }:
                raise InvestigationNotFoundError("Question revision parent does not exist")
            revision = QuestionRevision(
                question_revision_id=revision_id,
                revision_number=max(
                    (item.revision_number for item in record.question_revisions), default=0
                )
                + 1,
                parent_question_revision_id=parent,
                author=actor,
                created_at=self._now(),
                revision_reason=revision_reason,
                content=content,
                question_fingerprint=question_fingerprint(content),
            )
            return {
                "question_revisions": (*record.question_revisions, revision),
                "current_question_revision_id": revision.question_revision_id,
            }

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="question_revised",
            target_kind="question_revision",
            target_id=revision_id,
            reason=revision_reason,
            mutate=mutate,
        )

    def select_current_question_revision(
        self,
        investigation_id: str,
        *,
        source_question_revision_id: str,
        actor: Actor,
        token: MutationToken,
        revision_reason: str,
    ) -> MutationResult:
        record = self.store.load_record(investigation_id)
        source = _item_by_id(
            record.question_revisions,
            "question_revision_id",
            source_question_revision_id,
            "Question revision",
        )
        return self.add_question_revision(
            investigation_id,
            content=source.content,
            actor=actor,
            token=token,
            revision_reason=revision_reason,
            parent_question_revision_id=source_question_revision_id,
        )

    def activate(
        self,
        investigation_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        reason: str = "Investigation activated by analyst",
    ) -> MutationResult:
        return self._transition(
            investigation_id,
            actor=actor,
            token=token,
            from_state="draft",
            to_state="active",
            reason=reason,
        )

    def complete(
        self,
        investigation_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        reason: str = "Investigation completed by analyst",
    ) -> MutationResult:
        return self._transition(
            investigation_id,
            actor=actor,
            token=token,
            from_state="active",
            to_state="completed",
            reason=reason,
        )

    def reopen(
        self,
        investigation_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        reason: str = "Investigation reopened by analyst",
    ) -> MutationResult:
        return self._transition(
            investigation_id,
            actor=actor,
            token=token,
            from_state="completed",
            to_state="active",
            reason=reason,
        )

    def archive(
        self,
        investigation_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        reason: str = "Investigation archived by analyst",
    ) -> MutationResult:
        _require_human_actor(actor)
        def mutate(record: InvestigationRecord) -> dict:
            if record.lifecycle == "archived":
                raise InvestigationError("Investigation is already archived")
            return {
                "archived_from_lifecycle": record.lifecycle,
                "lifecycle": "archived",
            }

        index = self.store.load_index()
        focus = None if index.focused_investigation_id == investigation_id else _KEEP_FOCUS
        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="investigation_archived",
            target_kind="investigation",
            target_id=investigation_id,
            reason=reason,
            mutate=mutate,
            focused_id=focus,
            allow_archived=True,
        )

    def restore(
        self,
        investigation_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        reason: str = "Investigation restored by analyst",
    ) -> MutationResult:
        _require_human_actor(actor)
        def mutate(record: InvestigationRecord) -> dict:
            if record.lifecycle != "archived" or record.archived_from_lifecycle is None:
                raise InvestigationError("Only archived Investigations can be restored")
            return {
                "lifecycle": record.archived_from_lifecycle,
                "archived_from_lifecycle": None,
            }

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="investigation_restored",
            target_kind="investigation",
            target_id=investigation_id,
            reason=reason,
            mutate=mutate,
            allow_archived=True,
        )

    def create_hypothesis(
        self,
        investigation_id: str,
        *,
        text: str,
        linked_question_revision_ids: tuple[str, ...],
        actor: Actor,
        token: MutationToken,
        revision_reason: str,
    ) -> MutationResult:
        _require_human_actor(actor)
        hypothesis_id = opaque_id("hyp")

        def mutate(record: InvestigationRecord) -> dict:
            revision = HypothesisRevision(
                hypothesis_revision_id=opaque_id("hrev"),
                revision_number=1,
                author=actor,
                created_at=self._now(),
                revision_reason=revision_reason,
                text=text,
                linked_question_revision_ids=linked_question_revision_ids,
            )
            item = HypothesisRecord(
                hypothesis_id=hypothesis_id,
                current_revision_id=revision.hypothesis_revision_id,
                revisions=(revision,),
            )
            return {"hypotheses": (*record.hypotheses, item)}

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="hypothesis_created",
            target_kind="hypothesis",
            target_id=hypothesis_id,
            reason=revision_reason,
            mutate=mutate,
        )

    def revise_hypothesis(
        self,
        investigation_id: str,
        hypothesis_id: str,
        *,
        text: str,
        linked_question_revision_ids: tuple[str, ...],
        actor: Actor,
        token: MutationToken,
        revision_reason: str,
    ) -> MutationResult:
        _require_human_actor(actor)
        def mutate(record: InvestigationRecord) -> dict:
            item = _item_by_id(record.hypotheses, "hypothesis_id", hypothesis_id, "Hypothesis")
            if item.lifecycle != "active":
                raise InvestigationError("Retired Hypotheses must be restored before revision")
            revision = HypothesisRevision(
                hypothesis_revision_id=opaque_id("hrev"),
                revision_number=max(value.revision_number for value in item.revisions) + 1,
                parent_hypothesis_revision_id=item.current_revision_id,
                author=actor,
                created_at=self._now(),
                revision_reason=revision_reason,
                text=text,
                linked_question_revision_ids=linked_question_revision_ids,
            )
            replacement = item.model_copy(
                update={
                    "current_revision_id": revision.hypothesis_revision_id,
                    "revisions": (*item.revisions, revision),
                }
            )
            return {"hypotheses": _replace(record.hypotheses, "hypothesis_id", replacement)}

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="hypothesis_revised",
            target_kind="hypothesis",
            target_id=hypothesis_id,
            reason=revision_reason,
            mutate=mutate,
        )

    def set_hypothesis_lifecycle(
        self,
        investigation_id: str,
        hypothesis_id: str,
        *,
        lifecycle: Literal["active", "retired"],
        actor: Actor,
        token: MutationToken,
        reason: str,
    ) -> MutationResult:
        _require_human_actor(actor)
        def mutate(record: InvestigationRecord) -> dict:
            item = _item_by_id(record.hypotheses, "hypothesis_id", hypothesis_id, "Hypothesis")
            if item.lifecycle == lifecycle:
                raise InvestigationError(f"Hypothesis is already {lifecycle}")
            replacement = item.model_copy(update={"lifecycle": lifecycle})
            return {"hypotheses": _replace(record.hypotheses, "hypothesis_id", replacement)}

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind=f"hypothesis_{'restored' if lifecycle == 'active' else 'retired'}",
            target_kind="hypothesis",
            target_id=hypothesis_id,
            reason=reason,
            mutate=mutate,
        )

    def create_annotation(
        self,
        investigation_id: str,
        *,
        target_kind: str,
        target_id: str,
        text: str,
        actor: Actor,
        token: MutationToken,
        revision_reason: str,
    ) -> MutationResult:
        _require_human_actor(actor)
        annotation_id = opaque_id("ann")

        def mutate(record: InvestigationRecord) -> dict:
            revision = AnnotationRevision(
                annotation_revision_id=opaque_id("arev"),
                revision_number=1,
                author=actor,
                created_at=self._now(),
                revision_reason=revision_reason,
                text=text,
            )
            item = AnnotationRecord(
                annotation_id=annotation_id,
                target_kind=target_kind,
                target_id=target_id,
                current_revision_id=revision.annotation_revision_id,
                revisions=(revision,),
            )
            return {"annotations": (*record.annotations, item)}

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="annotation_created",
            target_kind="annotation",
            target_id=annotation_id,
            reason=revision_reason,
            mutate=mutate,
        )

    def revise_annotation(
        self,
        investigation_id: str,
        annotation_id: str,
        *,
        text: str,
        actor: Actor,
        token: MutationToken,
        revision_reason: str,
    ) -> MutationResult:
        _require_human_actor(actor)
        def mutate(record: InvestigationRecord) -> dict:
            item = _item_by_id(record.annotations, "annotation_id", annotation_id, "Annotation")
            if item.lifecycle != "active":
                raise InvestigationError("Archived Annotations must be restored before revision")
            revision = AnnotationRevision(
                annotation_revision_id=opaque_id("arev"),
                revision_number=max(value.revision_number for value in item.revisions) + 1,
                parent_annotation_revision_id=item.current_revision_id,
                author=actor,
                created_at=self._now(),
                revision_reason=revision_reason,
                text=text,
            )
            replacement = item.model_copy(
                update={
                    "current_revision_id": revision.annotation_revision_id,
                    "revisions": (*item.revisions, revision),
                }
            )
            return {"annotations": _replace(record.annotations, "annotation_id", replacement)}

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="annotation_revised",
            target_kind="annotation",
            target_id=annotation_id,
            reason=revision_reason,
            mutate=mutate,
        )

    def set_annotation_lifecycle(
        self,
        investigation_id: str,
        annotation_id: str,
        *,
        lifecycle: Literal["active", "archived"],
        actor: Actor,
        token: MutationToken,
        reason: str,
    ) -> MutationResult:
        _require_human_actor(actor)
        def mutate(record: InvestigationRecord) -> dict:
            item = _item_by_id(record.annotations, "annotation_id", annotation_id, "Annotation")
            if item.lifecycle == lifecycle:
                raise InvestigationError(f"Annotation is already {lifecycle}")
            replacement = item.model_copy(update={"lifecycle": lifecycle})
            return {"annotations": _replace(record.annotations, "annotation_id", replacement)}

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind=f"annotation_{'restored' if lifecycle == 'active' else 'archived'}",
            target_kind="annotation",
            target_id=annotation_id,
            reason=reason,
            mutate=mutate,
        )

    def attach_reference(
        self,
        investigation_id: str,
        *,
        reference: AuthorityReference,
        actor: Actor,
        token: MutationToken,
        reason: str,
    ) -> MutationResult:
        if reference.attached_by != actor or reference.attachment_state != "active":
            raise InvestigationError("Reference attachment actor or state is invalid")
        identity = self.store.analysis_identity()
        if reference.relative_path is not None:
            self.store._contained_path(reference.relative_path)
        if not self.authority_resolver.validate_reference(reference, identity.analysis_id):
            raise InvestigationNotFoundError("Authority reference does not resolve exactly")

        def mutate(record: InvestigationRecord) -> dict:
            return {"authority_references": (*record.authority_references, reference)}

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="authority_reference_attached",
            target_kind="authority_reference",
            target_id=reference.authority_reference_id,
            reason=reason,
            mutate=mutate,
        )

    def detach_reference(
        self,
        investigation_id: str,
        authority_reference_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        reason: str,
    ) -> MutationResult:
        def mutate(record: InvestigationRecord) -> dict:
            item = _item_by_id(
                record.authority_references,
                "authority_reference_id",
                authority_reference_id,
                "Authority reference",
            )
            if item.attachment_state == "detached":
                raise InvestigationError("Authority reference is already detached")
            replacement = item.model_copy(
                update={
                    "attachment_state": "detached",
                    "detached_at": self._now(),
                    "detached_by": actor,
                }
            )
            return {
                "authority_references": _replace(
                    record.authority_references, "authority_reference_id", replacement
                )
            }

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind="authority_reference_detached",
            target_kind="authority_reference",
            target_id=authority_reference_id,
            reason=reason,
            mutate=mutate,
        )

    def audit_page(
        self,
        investigation_id: str,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> dict:
        record = self.store.load_record(investigation_id)
        page_limit = _page_limit(limit)
        entries = [
            entry for entry in record.audit_entries if cursor is None or entry.record_revision > cursor
        ]
        page = entries[:page_limit]
        return {
            "items": [item.model_dump(mode="json") for item in page],
            "next_cursor": page[-1].record_revision if len(entries) > page_limit else None,
            "record_revision": record.record_revision,
            "record_fingerprint": record.record_fingerprint,
        }

    def repair_previews(self) -> tuple[RepairPreview, ...]:
        return self.store.preview_repairs()

    @_serialized_mutation
    def apply_repair(self, preview: RepairPreview, *, confirmed: bool) -> InvestigationIndex:
        return self.store.apply_repair(preview, confirmed=confirmed)

    def dependent_investigations(
        self, object_kind: Literal["session", "chart"], object_id: str
    ) -> tuple[str, ...]:
        identity = self.store.analysis_identity()
        dependencies = set(
            self.authority_resolver.dependent_investigations(
                object_kind, object_id, identity.analysis_id
            )
        )
        if object_kind == "session":
            index = self.store.load_index()
            for entry in index.entries:
                record = self.store.load_record(entry.investigation_id, index=index)
                if any(
                    selection.session_id == object_id
                    for revision in record.question_revisions
                    for selection in revision.content.sessions
                ):
                    dependencies.add(record.investigation_id)
        return tuple(sorted(dependencies))

    def _transition(
        self,
        investigation_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        from_state: str,
        to_state: str,
        reason: str,
    ) -> MutationResult:
        _require_human_actor(actor)
        def mutate(record: InvestigationRecord) -> dict:
            if record.lifecycle != from_state:
                raise InvestigationError(
                    f"Investigation must be {from_state} before transition to {to_state}"
                )
            return {"lifecycle": to_state}

        return self._mutate(
            investigation_id,
            actor=actor,
            token=token,
            event_kind=f"investigation_{to_state}",
            target_kind="investigation",
            target_id=investigation_id,
            reason=reason,
            mutate=mutate,
        )

    @_serialized_mutation
    def _mutate(
        self,
        investigation_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        event_kind: str,
        target_kind: str,
        target_id: str,
        reason: str,
        mutate: Callable[[InvestigationRecord], dict],
        focused_id: str | None | object = _KEEP_FOCUS,
        allow_archived: bool = False,
    ) -> MutationResult:
        index = self.store.load_index()
        self.store.assert_index_token(
            index, token.expected_index_revision, token.expected_index_fingerprint
        )
        record = self.store.load_record(investigation_id, index=index)
        if (
            record.record_revision != token.expected_record_revision
            or record.record_fingerprint != token.expected_record_fingerprint
        ):
            raise InvestigationConflictError(
                "The Investigation changed; refresh before retrying",
                current_revision=record.record_revision,
                current_fingerprint=record.record_fingerprint,
            )
        if record.lifecycle == "archived" and not allow_archived:
            raise InvestigationConflictError(
                "Archived Investigations are read-only until restored",
                current_revision=record.record_revision,
                current_fingerprint=record.record_fingerprint,
                next_safe_action="restore",
            )
        try:
            changes = mutate(record)
        except ValidationError as exc:
            raise InvestigationError(str(exc)) from exc
        now = self._now()
        next_revision = record.record_revision + 1
        audit = InvestigationAuditEntry(
            audit_event_id=opaque_id("audit"),
            record_revision=next_revision,
            event_kind=event_kind,
            actor=actor,
            timestamp=now,
            target_kind=target_kind,
            target_id=target_id,
            before_record_fingerprint=record.record_fingerprint,
            after_record_fingerprint="0" * 64,
            reason=reason,
        )
        payload = record.model_dump(mode="python")
        payload.update(changes)
        payload.update(
            {
                "updated_at": now,
                "updated_by": actor,
                "record_revision": next_revision,
                "record_fingerprint": "0" * 64,
                "audit_entries": (*record.audit_entries, audit),
            }
        )
        try:
            updated_record = _finalize_record(payload)
        except ValidationError as exc:
            raise InvestigationError(str(exc)) from exc
        self.store.write_record(updated_record)
        entries = list(index.entries)
        position = next(
            value
            for value, entry in enumerate(entries)
            if entry.investigation_id == investigation_id
        )
        entries[position] = InvestigationIndexEntry(
            investigation_id=updated_record.investigation_id,
            record_path=self.store.relative_record_path(updated_record.investigation_id),
            record_schema_version=updated_record.schema_version,
            record_revision=updated_record.record_revision,
            record_fingerprint=updated_record.record_fingerprint,
        )
        next_focus = (
            index.focused_investigation_id if focused_id is _KEEP_FOCUS else focused_id
        )
        if next_focus is not None:
            focused_record = (
                updated_record
                if next_focus == updated_record.investigation_id
                else self.store.load_record(next_focus, index=index)
            )
            if focused_record.lifecycle == "archived":
                raise InvestigationError("Archived Investigations cannot be focused")
        updated_index = _updated_index(index, entries=entries, focused_id=next_focus)
        self.store.write_index(updated_index)
        return _mutation_result(
            updated_record,
            updated_index,
            "restore" if updated_record.lifecycle == "archived" else "inspect",
        )

    def _summary(self, record: InvestigationRecord, conflicted: bool) -> InvestigationSummary:
        current = next(
            (
                item
                for item in record.question_revisions
                if item.question_revision_id == record.current_question_revision_id
            ),
            None,
        )
        return InvestigationSummary(
            investigation_id=record.investigation_id,
            title=record.title,
            lifecycle=record.lifecycle,
            current_question_revision_id=record.current_question_revision_id,
            current_question_text=current.content.question_text if current else None,
            updated_at=record.updated_at,
            record_revision=record.record_revision,
            record_fingerprint=record.record_fingerprint,
            integrity_status="conflict" if conflicted else "valid",
            hypothesis_count=len(record.hypotheses),
            annotation_count=len(record.annotations),
            active_authority_reference_count=sum(
                item.attachment_state == "active" for item in record.authority_references
            ),
        )

    def _validate_question(self, content: QuestionContent) -> None:
        identity = self.store.analysis_identity()
        for session in content.sessions:
            expected = identity.session_metadata.get(session.session_id)
            if expected is None:
                raise InvestigationError(
                    f"Question references unknown Analysis session {session.session_id}"
                )
            if expected != (session.event_year, session.event_name, session.session_name):
                raise InvestigationError(
                    f"Question session identity does not match {session.session_id}"
                )
        for subject in (*content.focal_subjects, *content.comparison_subjects):
            if subject.subject_kind == "driver" and subject.subject_id not in identity.driver_ids:
                raise InvestigationError(f"Unknown Analysis driver {subject.subject_id}")
            if subject.subject_kind == "team" and subject.subject_id not in identity.team_ids:
                raise InvestigationError(f"Unknown Analysis team {subject.subject_id}")
            if subject.subject_kind == "session" and subject.subject_id not in identity.session_ids:
                raise InvestigationError(f"Unknown Analysis session {subject.subject_id}")

    def _now(self) -> datetime:
        value = self._clock()
        if value.tzinfo is None or value.utcoffset() is None:
            raise InvestigationError("Investigation timestamps require a timezone")
        return value.astimezone(timezone.utc)


def _finalize_record(payload: dict) -> InvestigationRecord:
    provisional = InvestigationRecord.model_validate(payload)
    fingerprint = record_fingerprint(provisional)
    entries = list(provisional.audit_entries)
    entries[-1] = entries[-1].model_copy(update={"after_record_fingerprint": fingerprint})
    final = provisional.model_copy(
        update={"record_fingerprint": fingerprint, "audit_entries": tuple(entries)}
    )
    return InvestigationRecord.model_validate(final.model_dump(mode="python"))


def _mutation_result(
    record: InvestigationRecord, index: InvestigationIndex, next_action: str
) -> MutationResult:
    return MutationResult(
        investigation_id=record.investigation_id,
        record_revision=record.record_revision,
        record_fingerprint=record.record_fingerprint,
        index_revision=index.index_revision,
        index_fingerprint=index.index_fingerprint,
        next_safe_action=next_action,
    )


def _item_by_id(items, field: str, value: str, label: str):
    item = next((candidate for candidate in items if getattr(candidate, field) == value), None)
    if item is None:
        raise InvestigationNotFoundError(f"{label} does not exist: {value}")
    return item


def _replace(items, field: str, replacement):
    return tuple(
        replacement if getattr(item, field) == getattr(replacement, field) else item
        for item in items
    )


def _page_limit(limit: int) -> int:
    if limit < 1 or limit > MAX_PAGE_SIZE:
        raise InvestigationError(f"Page limit must be between 1 and {MAX_PAGE_SIZE}")
    return limit


def _require_human_actor(actor: Actor) -> None:
    if actor.kind != "human":
        raise InvestigationError("This mutation requires a human actor")


__all__ = [
    "AuthorityResolver",
    "InvestigationService",
    "RejectingAuthorityResolver",
]
