#!/usr/bin/env python3
"""Deterministic checks for the conventions in CONVENTIONS.md.

Runs every check against two trees - the pull request's merge result and the tip
of the branch it targets - and reports only what the pull request adds. Existing
debt (for example action labels that are still in Title Case) never fails a build,
while anything a change introduces does.

Usage:
    python3 .github/scripts/content_lint.py                  # whole tree, no baseline
    python3 .github/scripts/content_lint.py --base origin/main
    python3 .github/scripts/content_lint.py --base origin/main --format github

Exit code 1 if there is at least one new finding.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field

CONVENTIONS = "CONVENTIONS.md"
KINDS = ("actions", "advice", "extensions", "targetTypes")


# --------------------------------------------------------------------------- trees


class Tree:
    """The files of the working directory or of a git ref."""

    def __init__(self, ref: str | None = None):
        self.ref = ref
        if ref:
            out = subprocess.run(["git", "ls-tree", "-r", "--name-only", ref],
                                 capture_output=True, text=True, check=True).stdout
            self.paths = sorted(p for p in out.split("\n") if p)
        else:
            out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                                 capture_output=True, text=True, check=True).stdout
            self.paths = sorted(p for p in out.split("\n") if p and os.path.exists(p))

    def read(self, path: str) -> str | None:
        if self.ref:
            r = subprocess.run(["git", "show", f"{self.ref}:{path}"], capture_output=True, text=True)
            return r.stdout if r.returncode == 0 else None
        try:
            with open(path, encoding="utf-8") as fh:
                return fh.read()
        except (FileNotFoundError, UnicodeDecodeError):
            return None

    def entries(self, kind: str, name: str) -> list[str]:
        """Paths like actions/<id>/description.yml."""
        return [p for p in self.paths
                if p.startswith(kind + "/") and p.count("/") == 2 and p.endswith("/" + name)]


@dataclass(frozen=True)
class Finding:
    check: str
    path: str
    message: str
    line: int = 0

    def key(self):
        """Identity used to diff against the baseline. Excludes the line number on purpose,
        so that moving a block does not resurface every finding below it as new."""
        return (self.check, self.path, self.message)


@dataclass
class Result:
    findings: list[Finding] = field(default_factory=list)

    def add(self, *a, **kw):
        self.findings.append(Finding(*a, **kw))


# ------------------------------------------------------------------ description.yml


def parse_yml(text: str) -> dict:
    """Read the few top-level fields the checks need, without a YAML library.

    Returns {field: (value, line)} for top-level scalars, `label.one` / `label.other`,
    `shortLabel.one` / `shortLabel.other`,
    `tags` as [(tag, line)] and `icon` as the block text.
    """
    out: dict = {}
    lines = text.split("\n")
    section = None
    for i, raw in enumerate(lines, 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        top = re.match(r"^([A-Za-z_]+):\s*(.*)$", raw)
        if top:
            key, value = top.group(1), top.group(2).strip()
            section = key
            if key == "tags":
                out["tags"] = []
            elif key == "icon":
                out["icon"] = ""
            elif value and value not in ("|", ">", "|-", ">-"):
                out[key] = (value, i)
            continue
        if section == "tags":
            m = re.match(r"^\s*-\s+(.*)$", raw)
            if m:
                out["tags"].append((unquote(m.group(1).strip()), i))
        elif section == "icon":
            out["icon"] += raw + "\n"
        elif section in ("label", "shortLabel"):
            m = re.match(r"^\s+(one|other):\s*(.*)$", raw)
            if m:
                out[section + "." + m.group(1)] = (m.group(2).strip(), i)
    return out


def unquote(v: str) -> str:
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    return v


# ---------------------------------------------------------------- sentence case


# Words that keep their capital inside sentence case: product, vendor and technology
# names. Acronyms (all caps), words with inner capitals (DynamoDB, vSphere) and words
# with digits pass on their own. If a new name trips the check, add it here.
NAMES = set("""
    Steadybit Kubernetes Docker Linux Windows Microsoft Amazon AWS Azure Google Cloud
    Datadog Dynatrace Grafana Prometheus Instana Splunk Relic AppDynamics Honeycomb Gatling JMeter
    Postman Jenkins Kafka RabbitMQ Redis Valkey Memcached Postgres PostgreSQL MySQL Oracle Cassandra
    Elasticsearch OpenSearch MongoDB Kong Istio Envoy Linkerd Traefik Nginx Spring Boot Java Quarkus
    Netty Tomcat Jetty Helm Argo Rollout Rollouts Terraform Consul Vault Fargate Lambda Lambdas Aurora ElastiCache
    ZooKeeper Zookeeper Spanner Pub Sub Bigtable Memorystore Cosmos Entra Okta GitHub GitLab Slack Jira
    Loki Tempo Mimir Kibana Jaeger OpenTelemetry Python Go Node TypeScript JavaScript Ruby Rust Kotlin
    Ubuntu Debian Alpine OpenShift Rancher Tanzu VMware Cloudflare Akamai Chaos Toolkit Hub Reliability
    Enterprise Platform Demo Shopping Nomad Bottlerocket Containerd Podman Dapr Keptn Litmus Gremlin
    Sentinel Kubelet Karpenter Calico Cilium Gateway Ingress Fluent Bit Logstash Beats Vector Thanos Cortex
    Monday Tuesday Wednesday Thursday Friday Saturday Sunday
    January February March April May June July August September October November December
    I
""".split())

# Multi-word product names whose inner words keep their capitals.
NAME_PHRASES = [
    "Reliability Hub", "Steadybit Hub", "New Relic", "Microsoft SQL Server", "SQL Server", "Shopping Demo",
    "Cloud Foundry", "Google Cloud", "Compute Engine", "Cloud Run", "Cloud SQL", "Cloud Storage",
    "Cloud Functions", "Cloud DNS", "Cloud NAT", "App Engine", "Persistent Disk", "Persistent Disks", "Pub/Sub",
    "Availability Zone", "Availability Zones", "Auto Scaling", "Elastic Load Balancing",
    "Elastic Beanstalk", "Elastic Compute Cloud", "Application Load Balancer", "Application Load Balancers",
    "Network Load Balancer", "Network Load Balancers",
    "Fault Injection Simulator", "Fault Injection Service", "Systems Manager", "Secrets Manager",
    "API Gateway", "API Gateways", "Application Gateways", "HTTP Host", "Amazon MQ", "Well-Architected Framework",
    "Event Hubs", "Event Hub", "Event Grid", "Service Bus", "Container Apps", "App Service", "App Configuration",
    "Azure Functions", "Azure Function", "Function App", "Function Apps", "Virtual Machines", "Virtual Machine",
    "Scale Sets", "Scale Set", "Front Door", "Traffic Manager", "Key Vault", "Cosmos DB", "Load Balancer",
    "Load Balancers", "NAT Gateway", "Application Gateway", "API Management", "Storage Account",
    "Storage Queue", "Queue Storage", "Managed Disks", "Managed Disk", "Container App", "Kubernetes Service", "Kubernetes Engine", "Logic Apps", "Azure Storage",
    "Kafka Connect", "Schema Registry", "Envoy Gateway", "Kong Gateway", "Splunk Cloud Platform",
    "Splunk Observability Cloud", "Splunk Enterprise", "Splunk Platform", "Grafana Cloud",
    "Dynatrace Managed", "Mission Control", "Health Rule", "Health Rules", "NGINX Ingress Controller",
    "Content-Type", "Bad Gateway", "SNI/Host",  # an HTTP header, a status phrase, the TLS SNI / HTTP Host header
    "pull policy set to Always",  # Always is a Kubernetes imagePullPolicy value
]
NAME_PHRASE = re.compile(r"\b(?:" + "|".join(re.escape(n) for n in
                                             sorted(NAME_PHRASES, key=len, reverse=True)) + r")\b")

# Kept verbatim: placeholders, code, quotes, links and HTML.
MASK = re.compile(r"\[\[[^\]]*\]\]|\{\{[^}]*\}\}|`[^`]*`|\"[^\"]*\"|(?<![A-Za-z])'[^'\s][^']*'|\]\([^)]*\)|<[^>]+>|https?://\S+")
STEP_PREFIX = re.compile(r"^(?:(?:GIVEN|WHEN|THEN|AND)\s*:\s*)+")


def sentence_case_violation(text: str, labels: re.Pattern | None = None) -> str | None:
    """Return the first word that breaks sentence case, or None.

    Only the first word and names are capitalized. A word also starts fresh after a
    colon, a " - " / " — " separator or a sentence end, so "THEN: All pods are ready"
    and "Step 1 - Get your keys" pass. `labels` masks the labels of Hub entries, so prose
    may name another action by its label ("the Block TCP connections step").
    """
    t = STEP_PREFIX.sub("", text.strip())
    t = MASK.sub(lambda m: " " * len(m.group(0)), t)
    t = NAME_PHRASE.sub(lambda m: " " * len(m.group(0)), t)
    if labels:
        t = labels.sub(lambda m: "x" + " " * (len(m.group(0)) - 1), t)
    fresh = True
    for w in t.split():
        token = w.strip("*_~()[]{},.\"':;!?&/")
        if w in ("-", "—", "–", "|") or re.fullmatch(r"\(?\d+[a-z]?[.)]", w):
            fresh = True
            continue
        if not token:
            continue
        parts = re.split(r"[-/]", token)
        if fresh:
            parts = parts[1:]                       # "One-time": only the tail must be lowercase
        for part in parts:
            base = re.sub(r"['’]s$", "", part)
            if re.fullmatch(r"[A-Z][a-z]+", base) and base not in NAMES:
                return part
        fresh = w.endswith((":", "?", "!")) or (w.endswith(".") and w != "vs.")
    return None


def check_case(res: Result, path: str, what: str, text: str, line: int = 0, labels: re.Pattern | None = None):
    token = sentence_case_violation(text, labels)
    if token:
        res.add("sentence-case", path,
                f'{what} should be sentence case: "{text}" (capitalized "{token}"). '
                f'If "{token}" is part of an external product name and the vendor writes it this way, '
                f"consider adding it to the product names that keep their casing: NAMES (single words) "
                f"or NAME_PHRASES (multi-word names) in .github/scripts/content_lint.py", line)


HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def markdown_headings(text: str):
    infence = False
    for i, line in enumerate(text.split("\n"), 1):
        if re.match(r"^\s*(```|~~~)", line):
            infence = not infence
            continue
        m = HEADING.match(line)
        if m and not infence:
            yield i, m.group(2)


def json_line(raw: str, value: str) -> int:
    i = raw.find(json.dumps(value, ensure_ascii=False))
    if i < 0:
        i = raw.find(json.dumps(value))
    return raw.count("\n", 0, i) + 1 if i >= 0 else 0


# ----------------------------------------------------------------------- checks


def entry_labels(tree: Tree) -> dict:
    """{(kind, entry id): label} of every entry; a target type uses its `label.one`."""
    labels = {}
    for kind in KINDS:
        for path in tree.entries(kind, "description.yml"):
            y = parse_yml(tree.read(path) or "")
            label = y.get("label") or y.get("label.one")
            if label:
                labels[(kind, path.split("/")[1])] = unquote(label[0])
    return labels


def label_pattern(tree: Tree) -> re.Pattern | None:
    """Matches the multi-word labels of all entries, spelled exactly, so that prose may name them."""
    names = sorted({l for l in entry_labels(tree).values() if " " in l}, key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in names) + r")(?!\w)") if names else None


def check_entries(tree: Tree, res: Result):
    labels = label_pattern(tree)
    for kind in KINDS:
        for path in tree.entries(kind, "description.yml"):
            text = tree.read(path) or ""
            y = parse_yml(text)
            entry = path.split("/")[1]

            if "id" in y and unquote(y["id"][0]) != entry:
                res.add("id", path, f'id "{unquote(y["id"][0])}" does not match the directory name', y["id"][1])

            if "releaseDate" in y and not re.fullmatch(r"'\d{4}-\d{2}-\d{2}'", y["releaseDate"][0]):
                res.add("release-date", path,
                        f"releaseDate must be a quoted ISO date ('YYYY-MM-DD'): {y['releaseDate'][0]}",
                        y["releaseDate"][1])

            for key in ("label", "label.one", "label.other", "shortLabel.one", "shortLabel.other"):
                if key in y:
                    check_case(res, path, key, unquote(y[key][0]), y[key][1])
            # a scalar `shortLabel: Deployments` (as an action's label) or a missing form leaves the Hub without one
            short = [k for k in ("shortLabel.one", "shortLabel.other") if k in y]
            declared = re.search(r"^shortLabel:", text, re.M)
            if declared and len(short) < 2:
                line = text[: declared.start()].count("\n") + 1
                res.add("short-label", path, "shortLabel needs both forms, one and other", line)

            for tag, line in y.get("tags", []):
                check_case(res, path, "tag", tag, line)
            tags = [t for t, _ in y.get("tags", [])]
            for t in sorted({t for t in tags if tags.count(t) > 1}):
                res.add("tag-duplicate", path, f'tag "{t}" is listed more than once')

            if "description" in y:
                d = unquote(y["description"][0])
                check_case(res, path, "description", d, y["description"][1], labels)
                if len(d) > 150:
                    res.add("description", path,
                            f"description has {len(d)} characters, at most 150 are allowed: \"{d[:60]}…\"",
                            y["description"][1])

            icon = y.get("icon", "")
            svg = re.search(r"<svg\b[^>]*>", icon)
            if svg and re.search(r"\s(width|height)=", svg.group(0)):
                res.add("icon", path, "icon <svg> has a fixed width or height; keep only the viewBox")
            colors = re.findall(r'(?:fill|stroke)="([^"]+)"', icon)
            if any(c.lower() not in ("none", "currentcolor") and not c.startswith("url(") for c in colors):
                res.add("icon", path, "icon uses a fixed color; use currentColor for fill and stroke")

        for path in tree.entries(kind, "summary.mdx"):
            text = tree.read(path) or ""
            for line, title in markdown_headings(text):
                check_case(res, path, "heading", title, line)
            for line, name in parameter_names(text):
                check_case(res, path, "parameter", name, line, labels)

        for path in tree.entries(kind, "previews.yml"):
            for i, raw in enumerate((tree.read(path) or "").split("\n"), 1):
                m = re.match(r"^\s*(?:-\s+)?alt:\s*(.+)$", raw)
                if m:
                    check_case(res, path, "preview caption", unquote(m.group(1).strip()), i, labels)


def parameter_names(text: str):
    """Yield (line, name) for the first column of tables whose header starts with "Parameter"."""
    in_table = False
    for i, line in enumerate(text.split("\n"), 1):
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else None
        if cells is None:
            in_table = False
        elif not in_table:
            in_table = cells[0] == "Parameter"
        elif cells[0] and not re.fullmatch(r":?-+:?", cells[0]):
            yield i, cells[0]


# Links from one entry's summary to another entry: [text](/action/<id>)
ENTRY_LINK = re.compile(r"\[([^\]]+)\]\(/(action|extension|targetType|advice)/([^)#\s]+)\)")
LINK_KINDS = {"action": "actions", "extension": "extensions", "targetType": "targetTypes", "advice": "advice"}
LINK_SUFFIXES = ("", " action", " attack", " check", " extension", " target type", " advice")


def check_entry_links(tree: Tree, res: Result):
    """A link text that names another entry spells its label exactly as that entry does.

    Only casing is checked: "[Stress Memory](/action/…stress-mem)" against the label "Stress memory".
    A link text with other words ("this attack") is left alone.
    """
    labels = entry_labels(tree)
    for kind in KINDS:
        for path in tree.entries(kind, "summary.mdx"):
            for i, line in enumerate((tree.read(path) or "").split("\n"), 1):
                for m in ENTRY_LINK.finditer(line):
                    text, target = m.group(1), labels.get((LINK_KINDS[m.group(2)], m.group(3)))
                    if not target:
                        continue
                    for suffix in LINK_SUFFIXES:
                        expected = target + suffix
                        if text.lower() == expected.lower() and text != expected:
                            res.add("link-text", path,
                                    f'link text "{text}" should spell the label of {m.group(3)} as it is: "{expected}"', i)
                            break


def check_templates(tree: Tree, res: Result):
    for path in tree.entries("templates", "template.json"):
        raw = tree.read(path) or ""
        try:
            t = json.loads(raw)
        except json.JSONDecodeError as e:
            res.add("json", path, f"invalid JSON: {e.msg}", e.lineno)
            continue
        for key in ("templateTitle", "experimentName"):
            if t.get(key):
                check_case(res, path, key, t[key], json_line(raw, t[key]))
        tags = t.get("tags") or []
        for tag in tags:
            check_case(res, path, "tag", tag, json_line(raw, tag))
        for dup in sorted({x for x in tags if tags.count(x) > 1}):
            res.add("tag-duplicate", path, f'tag "{dup}" is listed more than once')
        for ph in t.get("placeholders") or []:
            if ph.get("name"):
                check_case(res, path, "placeholder name", ph["name"], json_line(raw, ph["name"]))
            for _, title in markdown_headings(ph.get("description") or ""):
                check_case(res, path, "placeholder heading", title, json_line(raw, ph.get("name") or ""))
        for _, title in markdown_headings(t.get("templateDescription") or ""):
            check_case(res, path, "description heading", title)
        for lane in t.get("lanes") or []:
            for step in lane.get("steps") or []:
                if step.get("customLabel"):
                    check_case(res, path, "step label", step["customLabel"], json_line(raw, step["customLabel"]))


def check_tag_spellings(tree: Tree, res: Result):
    """One spelling per concept: flag a tag that differs from another tag only in case."""
    seen: dict[str, dict[str, list[str]]] = {}
    for kind in KINDS:
        for path in tree.entries(kind, "description.yml"):
            for tag, _ in parse_yml(tree.read(path) or "").get("tags", []):
                seen.setdefault(tag.lower(), {}).setdefault(tag, []).append(path)
    for path in tree.entries("templates", "template.json"):
        try:
            tags = json.loads(tree.read(path) or "").get("tags") or []
        except json.JSONDecodeError:
            continue
        for tag in tags:
            seen.setdefault(tag.lower(), {}).setdefault(tag, []).append(path)
    for spellings in seen.values():
        if len(spellings) < 2:
            continue
        # The spelling most entries use is the established one.
        main = max(spellings, key=lambda s: (len(spellings[s]), s))
        for other, paths in spellings.items():
            if other != main:
                for path in paths:
                    res.add("tag-spelling", path, f'tag "{other}" is spelled "{main}" elsewhere; use one spelling')


CHECKS = [check_entries, check_entry_links, check_templates, check_tag_spellings]

# The platform reads index.json and re-downloads these directories only when lastChange is newer than its last sync.
SYNCED = ("templates", "actions", "extensions", "advice")


def check_last_change(head: Tree, base_ref: str, res: Result):
    """Content the platform syncs changed, but index.json's lastChange did not move forward."""
    changed = subprocess.run(["git", "diff", "--name-only", base_ref, "--", *SYNCED],
                             capture_output=True, text=True, check=True).stdout.split()
    if not changed:
        return

    def last_change(text: str | None) -> int:
        try:
            return int(json.loads(text or "{}").get("lastChange") or 0)
        except (json.JSONDecodeError, ValueError):
            return 0

    if last_change(head.read("index.json")) <= last_change(Tree(base_ref).read("index.json")):
        res.add("last-change", "index.json",
                f"{len(changed)} file(s) under {', '.join(SYNCED)} changed, but lastChange did not increase, so "
                f"platforms won't re-sync them. Set it to the current time: "
                f"jq --argjson ts \"$(date +%s)\" '.lastChange = $ts' index.json > index.tmp && mv index.tmp index.json")


def run(tree: Tree) -> Result:
    res = Result()
    for fn in CHECKS:
        fn(tree, res)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="git ref to compare against (e.g. origin/main)")
    ap.add_argument("--format", choices=["text", "github"], default="text")
    ap.add_argument("--check", action="append", help="only report these checks (e.g. sentence-case)")
    args = ap.parse_args()

    head = Tree()
    findings = run(head).findings
    if args.base:
        known = {f.key() for f in run(Tree(args.base)).findings}
        before = len(findings)
        findings = [f for f in findings if f.key() not in known]
        print(f"comparing against {args.base}: {before - len(findings)} pre-existing finding(s) ignored\n")
        check_last_change(head, args.base, (lc := Result()))
        findings += lc.findings
    if args.check:
        findings = [f for f in findings if f.check in args.check]

    for f in sorted(findings, key=lambda x: (x.path, x.line)):
        if args.format == "github":
            print(f"::error file={f.path},line={max(f.line, 1)}::[{f.check}] {f.message}")
        else:
            where = f"{f.path}:{f.line}" if f.line else f.path
            print(f"{where:90} [{f.check}] {f.message}")

    print(f"\n{len(findings)} finding(s)")
    if findings:
        print(f"\nThese are new relative to the base. See {CONVENTIONS} for the conventions.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
