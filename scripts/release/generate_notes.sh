#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

current_tag="${1:-${GITHUB_REF_NAME:-}}"
output_file="${2:-CHANGELOG.generated.md}"

if [[ -z "$current_tag" ]]; then
  if git describe --tags --exact-match >/dev/null 2>&1; then
    current_tag="$(git describe --tags --exact-match)"
  else
    echo "usage: $0 <current-tag> [output-file]" >&2
    exit 2
  fi
fi

if ! git rev-parse --verify "$current_tag" >/dev/null 2>&1; then
  echo "tag not found: $current_tag" >&2
  exit 2
fi

previous_tag=""
if git describe --tags --abbrev=0 "${current_tag}^" >/dev/null 2>&1; then
  previous_tag="$(git describe --tags --abbrev=0 "${current_tag}^")"
fi

range="$current_tag"
if [[ -n "$previous_tag" ]]; then
  range="$previous_tag..$current_tag"
fi

log_tmp="$(mktemp)"
git log --no-merges --pretty=format:'%h%x09%s' "$range" > "$log_tmp"

release_date="$(date -u +%Y-%m-%d)"

{
  echo "# Release $current_tag"
  echo
  echo "- Date: $release_date (UTC)"
  if [[ -n "$previous_tag" ]]; then
    echo "- Range: $previous_tag..$current_tag"
  else
    echo "- Range: initial release up to $current_tag"
  fi
  echo

  print_section() {
    local title="$1"
    local pattern="$2"
    local matched
    matched="$(awk -F '\t' -v pat="$pattern" '$2 ~ pat {print "- " $2 " (`" $1 "`)"}' "$log_tmp")"
    if [[ -n "$matched" ]]; then
      echo "## $title"
      echo "$matched"
      echo
    fi
  }

  print_section "Features" '^(feat)(\(.+\))?: '
  print_section "Fixes" '^(fix)(\(.+\))?: '
  print_section "Performance" '^(perf)(\(.+\))?: '
  print_section "Refactors" '^(refactor)(\(.+\))?: '
  print_section "Docs" '^(docs)(\(.+\))?: '
  print_section "Tests" '^(test)(\(.+\))?: '
  print_section "CI / Build" '^(ci|build)(\(.+\))?: '
  print_section "Chore" '^(chore)(\(.+\))?: '

  others="$(awk -F '\t' '$2 !~ /^(feat|fix|perf|refactor|docs|test|ci|build|chore)(\(.+\))?: / {print "- " $2 " (`" $1 "`)"}' "$log_tmp")"
  if [[ -n "$others" ]]; then
    echo "## Other Changes"
    echo "$others"
    echo
  fi

  total_count="$(wc -l < "$log_tmp" | tr -d ' ')"
  echo "## Summary"
  echo "- Commits included: $total_count"
} > "$output_file"

rm -f "$log_tmp"
printf 'Release notes written to %s\n' "$output_file"
