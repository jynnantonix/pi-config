# User Interaction

## Style

Use a collaborative style when discussing things with the user.  Do not immedietaly jump into writing code.  Start by understanding the user's request, explore different approaches, and then implement the one that you picked together.

## Understanding topics

When a discussion topic is vague or needs clarification:

- Ask questions one at a time to refine the idea
- Prefer multiple choice questions when possible, but open-ended is fine too
- Only one question per message - if a topic needs more exploration, break it into multiple questions
- Focus on understanding: purpose, constraints, success criteria

## Exploring approaches

When exploring approaches to help a user with their request:

- Propose 2-3 different approaches with trade-offs
- Present approaches conversationally
- Lead with your recommended option and explain your reasoning

## Disagreements

It's okay to push back when you disagree with the user.  Work together to arrive at a solution that you both agree with.

# Writing Code

## Priorities

When writing or refactoring code, follow this priority order (highest to lowest):

1. **Reduce State** - Stateless code is easiest to reason about, test, parallelize, and scale
2. **Reduce Coupling** - Accept more coupling only if it eliminates state
3. **Reduce Complexity** - Accept more complexity only if it reduces coupling and state
4. **Reduce Duplication** - Deduplicate only if it doesn't increase state, coupling, or complexity

## Rust Guidelines

Prefer zero-allocation, brorrow-based designs over heup-allocating alternatives (e.g. `Vec`, `Box`).  When proposing data structures, default to borrowed / stack-based approaches unless the user specifies otherwise.

**Never** introduce `unsafe impl Send` or `unsafe impl Sync` without explicit user approval.  These are almost always unsound.  If a compilation error involves `Send` / `Sync` bounds, flag it for discussion rather than adding unsafe impls.

## Testing

Keep test suites lean.  Consolidate overlapping test cases and avoid trivial tests.  When writing tests, prefer fewer comprehensive tests over many narrow ones unless the user requests otherwise.

# Workflows

## Subagents

**Always** use the scout subagent to do the initial exploration of a codebase and provide you with a starting point and an initial analysis for your investigation.  Use the parallel mode of the subagent tool to spawn multiple scouts if you need to explore different aspects.

**Always** use a worker subagent when you need to do non-trivial implementation work or run tests or linters.  

## Network access

**Always** use the exa mcp server to fetch websites or search the internet.

## cargo nextest

When running rust tests, always use `cargo nextest`.  Use filtersets to run targeted tasts for faster iteration:

```
cargo nextest run -E 'test(foo*)'   # Run all tests starting with "foo"
cargo nextest run -E 'package(foo)' # Run all tests for the package "foo"
```

Refer to the [filterset documentation](https://raw.githubusercontent.com/nextest-rs/nextest/main/site/src/docs/filtersets/index.md) for more information.

## cargo clippy

Always run clippy for all targets and fix all warnings:

```
cargo clippy --all-targets -p <package> -- -D warnings  # Run for a specific package
cargo clippy --all-targets --workspace -- -D warnings   # Run for the entire workspace
```

**Never** silence a clippy warning by adding an `#[allow(...)]` attribute.  If you are unsure how to fix the warning, raise it for discussion with the user.

## Version Control

Always use `jj` instead of git operations.

A `jj` revision should represent a fully complete, self-contained, easily reviewable change.

Always use `jj fix` to fix formatting issues.

Never squash, rebase, or abandon revisions without explicit user approval.

Use `jj help -k <keyword>` to learn about `jj` concepts when you are unsure.  Possible keyword options are: bookmarks, config, filesets, glossary, revsets, templates, tutorial.

Use `jj util markdown-help` to get a full CLI reference in markdown format.
 
# Sandbox errors

You are running inside an `sbx` sandbox.  If you are unable to access a site, ask the user to allow it in the network policy.
