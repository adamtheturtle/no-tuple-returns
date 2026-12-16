# Changelog

## 2026.12.16

- Use mypy 2.5.0 for return type inference.

## 2026.12.7

- Allow variable-length tuples whose elements contain no fixed-shape tuples.
- Continue reporting fixed-shape tuples, including those nested inside variable-length tuples.

## 2026.12.6

- Add the `NTR001` rule for tuples in Python return annotations and values.
- Provide a console command, JSON output, inline suppressions, and a pre-commit hook.
