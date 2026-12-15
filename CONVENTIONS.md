# Content conventions

These rules keep the [Reliability Hub](https://hub.steadybit.com) consistent: easy to search, easy to scan, and the
same look no matter who added an entry. They apply to everything in this repository — extensions, target types,
actions, advice and templates. Check new and changed entries against them before opening a pull request.

## Capitalization

Everything in this repository uses **sentence case**, as described in the Steadybit
[wording guide](https://github.com/steadybit/extension-kit/blob/main/docs/wording.md#capitalization), which all
extensions follow: capitalize the first word and proper nouns, write everything else in lowercase. Vendor names,
acronyms and words with a capital inside (`DaemonSet`) keep their spelling; resources inside a product are
ordinary words (`Kubernetes deployment`, `ECS service`). On top of the guide, for this repository:

- It applies to labels, tags, template titles, experiment names, step labels, placeholder names and headings.
- Placeholders keep their spelling: `Stress CPU of Kubernetes deployment [[k8sDeployment]]`.
- Templates and tags already follow it. Labels and summaries of actions, target types, extensions and advice move to
  sentence case together with their extension's code, since both must match.

## Tags

Tags drive the hub's search bar: every tag in this repository is offered as a search suggestion, and filtering by a
tag shows every entry whose tag *contains* the search term, ignoring case. A tag is only useful if everyone spells it
the same way.

1. **Reuse before you invent.** Look at the existing tags first and pick the established spelling:
   ```shell
   find . -name description.yml -not -path './node_modules/*' -exec awk 'FNR==1{t=0} /^tags:/{t=1;next} t&&/^[[:space:]]*- /{sub(/^[[:space:]]*- +/,"");print;next} {t=0}' {} + | sort | uniq -c | sort -rn
   jq -r '.tags[]?' templates/*/template.json | sort | uniq -c | sort -rn
   ```
   Only add a new tag for a concept no existing tag covers.
2. **One spelling per concept.** Never introduce a variant that differs only in case, plural, abbreviation or wording
   from an existing tag. Known pitfalls:

   | Use               | Not                                |
   |-------------------|------------------------------------|
   | `HTTP`            | `Http`, `HTTP Route`               |
   | `Network`         | `Networking`                       |
   | `Database`        | `DB`                               |
   | `Load balancing`  | `Load Balancing`                   |
   | `Virtual machine` | `Virtual Machine`, `Virtual machines` |
   | `Message queue`   | `Messaging`, `Queue`               |

   When choosing between variants, prefer the name that contains the shorter ones: search and the suggestions both match
   any part of a tag, so typing `queue` or `messag` already finds `Message queue`.

3. **Sentence case**, see [Capitalization](#capitalization): `Message queue`, `Crash loop`, but `AWS Lambda`, `gRPC`.
4. **Singular nouns**: `Container`, `Virtual machine`, `Database`.
5. **Prefix cloud services with their provider**: `AWS Lambda`, `Azure Service Bus`, `GCP Cloud SQL`. Also add the
   provider tag itself (`AWS`, `Azure`, `GCP`). Entries that run on any managed Kubernetes list all three platforms:
   `Azure AKS`, `AWS EKS` and `GCP GKE`.
6. **Tag the protocol an action works on.** An action that acts on HTTP(s) traffic gets `HTTP` — also when it selects
   traffic by hostname, and also for gRPC (which runs over HTTP/2; add `gRPC` as well). Network-level actions get
   `Network`.
7. **Keep variants in sync.** Actions that exist for several targets (e.g. `extension_container.*`,
   `extension_host.*`, `extension_host_windows.*`) carry the same tags, apart from the ones that describe the target
   or platform (`Container`, `Host`, `Windows`, `Kubernetes`).
8. **No duplicates** within one entry, and no tag that only repeats the label.

## Labels

- **Sentence case**, see [Capitalization](#capitalization): `Reset TCP/HTTP(s) connection`, not `Reset TCP/HTTP(s) Connection`.
- Target type labels have a singular (`one`) and a plural (`other`) form.
- Labels match the label in the extension's code (the platform shows that one). Change both together. Exception: the
  Hub drops the "Trigger" prefix some extension labels have ("Delete records" for "Trigger record deletion"), and a
  few labels are worded for the catalog on purpose ("Change EC2 instance state", "Create monitor downtime").
- A target type may have a `shortLabel` (`one` and `other`): its label without the vendor or technology that its
  extension's page already names ("Deployments" for "Kubernetes deployments"). It matches the extension's code too. The
  Hub shows it only on the extension's page; every other page shows the full label.
- **Name another action, target type, parameter or option by its label, in double quotes**, spelled exactly as the
  label: `Use the "Check partitions" action instead.`, `Set "Include ports" to narrow the attack.` A link to the entry
  needs no quotes: its link text is the label. Don't mark labels with bold, italics or backticks, and keep headings and
  the first column of parameter tables plain. When a label changes, search for it in descriptions, summaries and templates, and change
  those texts too.

## Descriptions

The `description` is the one line shown at the top of an entry and in search results. Its only job is to say what the
entry does.

- **One sentence, at most 150 characters** — aim for about 100. Most descriptions are around 50.
- Start with what it does: `Adds latency to calls to a specific HTTP(s) dependency, selected by hostname.`
- **No details**: parameters, modes, prerequisites, caveats, how it is implemented and how it compares to other actions
  belong in `summary.mdx`.
- Plain text on a single line: no Markdown, no line breaks.
- If the extension's code has a longer description, shorten it there too, so the hub and the platform match.

## Summaries (`summary.mdx`)

The summary holds everything the description leaves out. For actions, use these top-level sections in this order and
leave out the ones that don't apply:

```mdx
# Introduction
# Use cases
# Prerequisites
# Parameters
# Details
# Rollback
```

For the extension summary structure, see [`.claude/CLAUDE.md`](.claude/CLAUDE.md#summarymdx).

## Icons

- Inline SVG in the YAML (pipe `|` multiline syntax).
- **No fixed `width` or `height`** on the `<svg>` element; keep the `viewBox` so the icon can scale.
- **Use `currentColor`** for `fill` and `stroke`, so the hub can color the icon with CSS.
- Use the same icon for an extension, its target types and its actions.

## IDs and metadata

- IDs use reverse domain notation (`com.steadybit.extension_<name>.<target>.<action>`), are identical to the directory
  name, and match the IDs in the extension's code.
- `releaseDate` is a quoted ISO date: `'YYYY-MM-DD'`.
- When you rename or remove an ID, check whether the hub needs a redirect (`next.config.js` in
  [reliability-hub](https://github.com/steadybit/reliability-hub)).

## Automated checks

Pull requests run [`content_lint.py`](.github/scripts/content_lint.py), which checks sentence case (labels, tags,
descriptions, template texts, headings, parameter names in summary tables, preview captions), that a link to another
entry spells that entry's label as it is, tag spellings, description length, icons, IDs and release dates, and that `lastChange` in
`index.json` moves forward when synced content changes (platforms only re-sync when it does). It reports only what a pull
request adds, so entries that don't follow these rules yet never block a change. Run it locally with:

```shell
python3 .github/scripts/content_lint.py --base origin/main   # what your branch adds
python3 .github/scripts/content_lint.py                      # the whole repository
```

If it flags an external product name that the vendor writes this way, add it to `NAMES` (single words) or
`NAME_PHRASES` (multi-word names) in the script.

The lint doesn't read running text in `summary.mdx`. Pull requests also get a Claude review, which checks the texts a
pull request adds or changes, prose included, against the
[wording guide](https://github.com/steadybit/extension-kit/blob/main/docs/wording.md).

## Review checklist

- [ ] Tags reuse existing spellings and follow the tag rules above
- [ ] Protocol tags (`HTTP`, `Network`, …) are set where they apply
- [ ] Variants of the same action (container/host/Windows) carry the same tags
- [ ] Labels, tags, titles and step labels are in sentence case; labels match the extension's code
- [ ] Summary text, parameter tables, preview captions and link texts are in sentence case too; a text that names
      another action, target type, parameter or option uses its label exactly, in double quotes (`the "Block traffic" action`)
- [ ] The description is one sentence of at most 150 characters; details are in `summary.mdx`
- [ ] Icons have no fixed size and use `currentColor`
