# skb: a skill bank for Claude Code

Keep every agent skill you like in one place. Load the ones you need into the
current worktree, even while a session is running. The rest stay out of context.

`skb` is one Python file with no dependencies. It needs Python 3.12+, git, and
Linux or macOS.

## Install

    git clone https://github.com/gaborm88/SkillBank.git ~/.local/share/skb
    mkdir -p ~/.local/bin
    ln -s ~/.local/share/skb/skb ~/.local/bin/skb    # must be on your PATH

## Quick start

    skb add anthropics/skills         # 1. fill the bank
    cd your-project && skb            # 2. pick skills with space, s saves them for this repo
    skb load                          # 3. in any new worktree: load the saved set

## Commands

    skb add owner/repo taste          # copy a repo's skills into the family "taste"
    skb add owner/repo --list         # look first
    skb add https://github.com/owner/repo/tree/main/skills/one taste
    skb add ~/my-skills mine          # or copy a local folder
    skb remove taste/some-skill       # delete from the bank

    skb load taste                    # load a family, or taste/some-skill
    skb unload                        # unload everything here
    skb default taste mine            # set this repo's saved set by name
    skb list                          # what is in the bank; * means loaded here

    skb check                         # what is outdated? what did I customize?
    skb diff some-skill               # my changes against the original
    skb update                        # update everything I have not customized

Run it in a second terminal and the model is not involved at all. Running
`! skb load taste` inside Claude Code also works, but adds the command and its
output to the conversation. A loaded skill costs what any skill costs: its name
and description in context, and its body when used.

If a loaded skill does not show up, run `/reload-skills`.

## How it works

- The bank is `~/skill-bank/<family>/<skill>/`, or `$SKB_HOME`. It is separate
  from this tool, so your skills and repo names stay out of the public repo.
- Loading creates a symlink in the worktree's `.claude/skills/`, listed in
  `.git/info/exclude` so git ignores it. Worktrees can load different skills.
- Editing a loaded skill edits the bank copy, for every worktree using it. It
  then shows as `customized`.
- `bank.json` records each skill's source, commit and content hash. Repo
  defaults are keyed by the `origin` URL, without credentials.

| Status | Meaning |
|---|---|
| `outdated` | upstream changed since you added or updated it |
| `customized` | your copy differs from what was installed |
| `local` | added from a folder, so there is no upstream to compare with |
| `gone` | no longer exists upstream; your copy is kept |
| `unchecked` | upstream not fetched on this computer yet; run `skb check` |

`skb update` never overwrites a customized skill unless you name it with
`--force`. It does not merge.

## Several computers

Create an empty **private** git repo, then on each computer:

    skb sync git@github.com:you/my-bank.git    # first time
    skb sync                                   # after that

Skills are instructions and scripts your agent may follow. Read what you add.

## Test

    python3 -m unittest discover tests
