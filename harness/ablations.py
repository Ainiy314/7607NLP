"""T14: change one policy per parent system; retain publication safeguards."""
from harness.candidate_archive import candidate_instruction
from harness.curate_mem import CurateMem
from harness.revise_merge import ReviseMerge, plan_batch


class ReviseMergeOverwrite(ReviseMerge):
    """Retrieve normally, replace the top match without relation classification."""

    name = "revise_merge_overwrite"

    async def plan(self, ctx, last_cursor):
        return await plan_batch(ctx, last_cursor, always_overwrite=True)


class CurateMemNoSelection(CurateMem):
    """Extract all user assertions/requests, without usefulness selection."""

    name = "curate_mem_no_selection"

    def archive_instruction(self, messages):
        return candidate_instruction(messages, select=False)
