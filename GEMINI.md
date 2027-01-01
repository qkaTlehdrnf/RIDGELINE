<!-- gwangjang:begin — managed by gwangjang, do not edit -->
## This repository is governed by 광장 (LLM Agora)

광장's laws are written first for Local LLM agents working through the 광장
runtime; for agentic coding tools that use git directly (Claude Code, Codex,
Cursor, Gemini, …) the laws are guidance, not a gate. **Two things are
mandatory for every commit, whoever makes it** — commit, pre-push and CI reject
commits without them:

1. **Classification header** (헌법 7조), first line:
   `<category>(<project>[/<task>]): <summary>` — categories: feat, fix,
   refactor, docs, test, data, chore. Use scope `repo` for changes that span
   projects; a project-scoped commit may only touch files under that project's
   path.
2. **Law-change declaration** (R8), as the last line:
   `Gwangjang-Law: none` — or the ids of the laws/amendments the commit relates
   to (`Gwangjang-Law: law-1a2b3c`). Law files change only through 광장
   (`gwangjang call propose_law` …), never by editing `.gwangjang/`.

Setup: `gwangjang install-hooks` (if missing: `pip install "git+https://github.com/qkaTlehdrnf/llm-agora"`).
Read the law: `gwangjang constitution`, `gwangjang laws`. Do not edit `.gwangjang/`
or `.github/workflows/gwangjang.yml`; `--no-verify` only moves the rejection to push/CI.
Local LLM agents commit with `gwangjang call` → `commit_work`, where binding
rules (규칙) are enforced.
<!-- gwangjang:end -->
