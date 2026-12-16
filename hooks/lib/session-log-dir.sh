#!/usr/bin/env bash
# Create production/session-logs/ and keep it out of the project's git.
#
# WHY: docs/directory-structure.md has always called this folder gitignored,
# but nothing made it so. Two projects (2026-12-09 baezzi-tteokbokki, ZZZ-Project)
# each had to add an ignore line or pull committed hook logs back out.
#
# OPT OUT (a project that wants to commit its session logs): put any
# .gitignore of your own in production/session-logs/ without a bare "*" line,
# e.g. one comment line. An existing .gitignore there is never overwritten.
#
# USAGE
#   SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
#   . "$SCRIPT_DIR/lib/session-log-dir.sh"; studio_session_log_dir
#   echo ... >> "$SESSION_LOG_DIR/x.log"
studio_session_log_dir() {
    SESSION_LOG_DIR="production/session-logs"
    mkdir -p "$SESSION_LOG_DIR" 2>/dev/null || return 0
    [ -e "$SESSION_LOG_DIR/.gitignore" ] && return 0
    printf '%s\n' \
        '# claude-code-studios: session logs stay on this machine.' \
        '# To commit them, replace this file with one that has no bare "*" line.' \
        '*' > "$SESSION_LOG_DIR/.gitignore" 2>/dev/null
    return 0
}
