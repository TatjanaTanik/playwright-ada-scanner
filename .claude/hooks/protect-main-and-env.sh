#!/bin/bash
# PreToolUse hook: runs before every Bash, Edit, Write and NotebookEdit call Claude makes.
# It stops two things:
#   1. git commit / git push while the current branch is main or master
#   2. any edit to .env (it holds the board tokens and keys)
# Exit 0 = let the tool run. Exit 2 = block it: Claude Code cancels the call and
# shows what we print to stderr to Claude, so it knows why.

# Print the reason to stderr and block the tool call
block() {
  echo "Blocked by .claude/hooks/protect-main-and-env.sh: $1" >&2
  exit 2
}

# jq reads the JSON below. Without it we can't check anything, so block
# rather than let everything through silently
if ! command -v jq >/dev/null 2>&1; then
  block "jq is not installed, so this safety hook can't check the call. Install it with: ! brew install jq"
fi

# Claude Code sends the tool call as JSON on stdin; read it once
input=$(cat)

# Pick out the fields we need ("" when this tool doesn't have that field)
tool_name=$(jq -r '.tool_name // ""' <<<"$input")
command=$(jq -r '.tool_input.command // ""' <<<"$input")
file_path=$(jq -r '.tool_input.file_path // .tool_input.notebook_path // ""' <<<"$input")
# The folder Claude is working in: we ask git for the branch there
cwd=$(jq -r '.cwd // ""' <<<"$input")

# ---------- Rule 1: no edits to .env ----------
# Edit, Write and NotebookEdit all name the file they are about to change
if [[ "$tool_name" == "Edit" || "$tool_name" == "Write" || "$tool_name" == "NotebookEdit" ]]; then
  # Only a file called exactly ".env": .env.example has no secrets, so it may change
  if [[ "$(basename "$file_path")" == ".env" ]]; then
    block "$file_path holds secrets (tokens, keys) and must not be edited by Claude. Change it yourself, by hand."
  fi
fi

# ---------- Rule 2: no git commit / git push on main or master ----------
if [[ "$tool_name" == "Bash" ]]; then
  # Does the command run "git ... commit" or "git ... push"? Whole words only,
  # so "git commit -m ...", "git -C dir push" and "a && git push" all count
  if grep -Eq '(^|[^[:alnum:]_./-])git([[:space:]].*)?[[:space:]](commit|push)([[:space:]]|$)' <<<"$command"; then
    # Ask git which branch is checked out in Claude's working folder.
    # symbolic-ref (not rev-parse) also works before the first commit of a new repo.
    # Empty if the folder isn't a git repository: then there is nothing to protect
    branch=$(git -C "${cwd:-.}" symbolic-ref --short HEAD 2>/dev/null)
    if [[ "$branch" == "main" || "$branch" == "master" ]]; then
      block "you are on '$branch'. Commits and pushes go on a feature branch: git checkout -b feature/<name>"
    fi
  fi
fi

# Nothing matched: let the tool run
exit 0
