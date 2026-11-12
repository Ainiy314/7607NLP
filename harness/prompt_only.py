"""T11 prompt overrides scoped to one bot; no candidate/index/update machinery."""
from contextvars import ContextVar
import hashlib
import json
from pathlib import Path

import nanobot.agent.memory as memory

PROMPTS = Path(__file__).with_name('prompts')
_ARCHIVE_POLICY = ContextVar('prompt_only_archive_policy', default='')


def install_archive_hook():
    original = memory.render_template
    if getattr(original, '_prompt_only_hook', False):
        return

    def render(name, *args, **kwargs):
        text = original(name, *args, **kwargs)
        policy = _ARCHIVE_POLICY.get()
        # Another scoped renderer can wrap this adapter. Avoid adding the same
        # immutable policy twice if both hooks are installed in either order.
        return text + '\n\n' + policy if policy and name == 'agent/consolidator_archive.md' and policy not in text else text

    render._prompt_only_hook = True
    memory.render_template = render


def attach_archive_policy(archiver, policy):
    """Preserve archive inputs, persistence, return values and failure behavior.

    The ContextVar is set only during this instance's archive call, so another
    bot/task (including a CurateMem archiver) sees its own original template.
    """
    if getattr(archiver, '_prompt_only_attached', False) or getattr(archiver, '_candidate_attached', False):
        raise ValueError('Archive already has a memory-policy override')
    install_archive_hook()
    original = archiver.archive

    async def archive(source_messages, **kwargs):
        token = _ARCHIVE_POLICY.set(policy)
        try:
            return await original(source_messages, **kwargs)
        finally:
            _ARCHIVE_POLICY.reset(token)

    archiver.archive = archive
    archiver._prompt_only_attached = True


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def setup_prompts(ctx):
    archiver = ctx.bot._loop.consolidator.archiver
    if getattr(archiver, '_prompt_only_attached', False) or getattr(archiver, '_candidate_attached', False):
        raise ValueError('Archive already has a memory-policy override')
    archive_policy = (PROMPTS / 'prompt_only_archive.md').read_text(encoding='utf-8')
    dream_policy = (PROMPTS / 'prompt_only_dream.md').read_text(encoding='utf-8')
    base_dream = memory.MemoryStore.default_dream_prompt()
    dream = base_dream + '\n\n' + dream_policy
    directory = ctx.workspace / 'prompts'
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'dream.md').write_text(dream, encoding='utf-8', newline='')
    (directory / 'prompt_only_archive_policy.md').write_text(archive_policy, encoding='utf-8', newline='')
    manifest = dict(version='prompt-only-v1',
        archive_policy_sha256=_sha(archive_policy), base_dream_sha256=_sha(base_dream),
        dream_policy_sha256=_sha(dream_policy), effective_dream_sha256=_sha(dream),
        maintenance='nanobot_default', expiry='model instruction only')
    (directory / 'prompt_only_manifest.json').write_text(
        json.dumps(manifest, indent=2), encoding='utf-8')
    attach_archive_policy(archiver, archive_policy)
