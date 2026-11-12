"""Join validated Dream edits to durable index publication and prompt-time expiry."""
from harness.fact_index import FactIndex, render
import hashlib
import re


class IndexedMemory:
    def __init__(self, workspace):
        self.index = FactIndex(workspace)

    def initialize_empty(self, now, cursor=0):
        state = self.index.load()
        return state if state is not None else self.index.commit([], now, cursor)

    def initialize_existing(self, now, cursor=0):
        """Import legacy lines verbatim with file provenance, never invent user evidence."""
        state = self.index.load()
        if state is not None:
            return state
        from harness.fact_index import FILES
        files = {name: (self.index.root / name).read_text(encoding="utf-8")
                 if (self.index.root / name).exists() else "" for name in FILES}
        entries = []
        for name, text in files.items():
            for line, value in enumerate(text.splitlines(), 1):
                if not value.strip():
                    continue
                entry = dict(id=hashlib.sha256(f"{name}:{line}:{value}".encode()).hexdigest()[:20],
                                    subject="legacy memory (unverified attribution)", attribute="imported text",
                                    value=value, conditions=[], valid_from=None, valid_until=None, file=name,
                                    sources=[dict(session_key=f"legacy-file:{name}", source_turn=line - 1,
                                                  evidence=value, provenance="legacy_file", line=line)])
                # Recover explicit fields from our own canonical format; keep the
                # original line as provenance. Unstructured text stays unattributed.
                match = re.fullmatch(r"- ([^/\r\n]+) / ([^:\r\n]+): (.+)", value)
                if match:
                    subject, attribute, body = match.groups()
                    validity = re.search(r"; validity: (\*|\d{4}-\d{2}-\d{2}) to (\*|\d{4}-\d{2}-\d{2})$", body)
                    if validity:
                        entry.update(valid_from=None if validity[1] == "*" else validity[1],
                                     valid_until=None if validity[2] == "*" else validity[2])
                        body = body[:validity.start()]
                    body, separator, conditions = body.partition("; conditions: ")
                    if separator:
                        entry["conditions"] = conditions.split("; ")
                    body = body.removesuffix("; status: upcoming (not yet in effect)")
                    entry.update(subject=subject.strip(), attribute=attribute.strip(), value=body)
                entries.append(entry)
        return self.index.commit(entries, now, cursor, initial_files=files)

    async def publish(self, entries, now, cursor, dream, validate):
        """Run Dream against exact rendered targets; reject drift before publication.

        dream(files) may modify the two allowed files. validate(before, after) must
        independently check semantic retention. Both are injected to preserve ledger
        instrumentation. Return False after restoring memory on rejection.
        """
        self.last_publication = None
        old = self.index.load()
        if old is None:
            raise ValueError("initialize existing memory before publishing")
        if cursor <= old["cursor"]:
            raise ValueError("cursor must advance for new facts")
        if now < old["rendered_at"]:
            raise ValueError("clock moved backwards")
        expected, _ = render(entries, now)
        before, _ = render(old["entries"], old["rendered_at"])
        # Journal protects both failed callbacks and process interruption during Dream.
        from harness.fact_index import atomic_json, FILES
        undo = {name: (self.index.root / name).read_text(encoding="utf-8")
                for name in (*FILES, "memory/fact_index.json")}
        atomic_json(self.index.journal, undo)
        try:
            completed = await dream(expected)
            after = {name: (self.index.root / name).read_text(encoding="utf-8")
                     if (self.index.root / name).exists() else "" for name in expected}
            self.last_publication = dict(completed=bool(completed),
                                         differing_files=[name for name in expected if after[name] != expected[name]],
                                         expected=expected, actual=after)
            accepted = completed and after == expected and await validate(before, after)
        except BaseException:
            self.index._restore(undo)
            raise
        self.index._restore(undo)
        if not accepted:
            return False
        self.index.commit(entries, now, cursor)
        return True

    def before_prompt(self, now):
        """Must run before context construction, not after the answer has started."""
        state = self.index.load()
        if state is None:
            raise ValueError("index not initialized")
        return self.index.refresh(now) if state["rendered_at"] != now else state

    async def answer(self, now, answer_callback):
        self.before_prompt(now)
        return await answer_callback()
