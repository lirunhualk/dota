#!/usr/bin/env python3
"""Audit the R135 -> R141 validation-only redistribution, not gameplay.

The manifest pins one reviewed layout. New gates require a separately reviewed
manifest update. This tool never runs, substitutes for, or waives the real CI.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

JOBS = ("verify_candidate", "verify_candidate_legacy", "verify_history", "verify_history_legacy")
BASE_NAME = "R135 exact visible hovered enemy tower range margin full verification"
NEW_NAME = "R141 exact lossless four-job validation capacity maintenance"
BASE = "23483add131e7d4eb241b1f13dd25be63d6cf137"
BASE_TREE = "394f0115fe9d3b250683ce01448f17b6533f6afb"
BASE_PARENT = "844cc98dcb15ba9f328c9f61c7b4ccfe51d5b2a1"
CANDIDATE = "__R141_CANDIDATE__"
TREE = "__R141_TREE__"
CALIBRATION = "      - name: Calibrate actual headed focus loss using standard Chromium and Xvfb\n"
EXTRA_TIMEOUT = '          timeout 180s node --import tsx scripts/verify-wave-rule-parity.mjs "$RUNNER_TEMP/r141-parent"'
MARKER_LEGACY = "      # R141_LEGACY_R118_R113_REMOVED\n"

class AuditError(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise AuditError(message)

def digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def partitions(s):
    chunks = re.split(r"^  (?=verify_[a-z_]+:)", s, flags=re.M)
    require(len(chunks) == 5, "exactly four known jobs required")
    require([x.splitlines()[0] for x in chunks[1:]] == [x+":" for x in JOBS], "job order or identity changed")
    return chunks

def group_slice(s, group):
    start = s.index(f"      - name: Exact {group} source and bounded production build")
    markers = list(re.finditer(r"^      (?:- name: |# R141_)", s[start:], re.M))
    require(len(markers) >= 3, f"missing end of complete {group}")
    return s[start:start+markers[2].start()]

def groups(s):
    found = re.findall(r"^      - name: Exact (r\d+_parent) source and bounded production build$", s, re.M)
    require(len(found) == len(set(found)), "duplicate historical group")
    return {k: group_slice(s,k) for k in found}

def per_job_groups(s):
    return {k: list(groups(x)) for k,x in zip(JOBS,partitions(s)[1:])}

def current_commands(s):
    result = {}
    for k,x in zip(JOBS[:2],partitions(s)[1:3]):
        result[k] = [line for line in x.splitlines() if re.match(r"^\s+timeout.*--url http://127\.0\.0\.1:3165/",line)]
    return result

def timeouts(s):
    return [line for line in s.splitlines() if re.match(r"^\s+timeout\s",line)]

def replacement(s, old, new):
    require(s.count(old)==1, "expected exact structural marker not unique: "+old[:100])
    return s.replace(old,new,1)

def marker(s, name):
    first=f"      # R141_{name}_BEGIN\n"
    last=f"      # R141_{name}_END\n"
    require(s.count(first)==s.count(last)==1, f"marker {name} absent or duplicated")
    a=s.index(first); b=s.index(last,a)+len(last)
    return s[a:b]

def normalize_identity(text, candidate, tree):
    require(re.fullmatch(r"[0-9a-f]{40}",candidate) and re.fullmatch(r"[0-9a-f]{40}",tree),"invalid exact candidate identifiers")
    require(text.count(f"ref: '{candidate}'")==4,"not four exact candidate checkouts")
    require(text.count(f'test "$(git rev-parse HEAD^)" = \'{BASE}\'')==4,"wrong expected parent")
    # Only candidate checkout/direct HEAD identity lines change. Historical
    # artifact/worktree identifiers are never altered.
    return (text.replace(f"ref: '{candidate}'",f"ref: '{CANDIDATE}'")
                .replace(f'test "$(git rev-parse HEAD)" = \'{candidate}\'',f'test "$(git rev-parse HEAD)" = \'{CANDIDATE}\'')
                .replace(f'test "$(git rev-parse HEAD^{{tree}})" = \'{tree}\'',f'test "$(git rev-parse HEAD^{{tree}})" = \'{TREE}\''))

def outcome_strings(s, keys):
    values = {
        "BUILD_OUTCOMES": " ".join("${{ steps."+k+"_build.outcome }}" for k in keys),
        "HISTORY_OUTCOMES": " ".join("${{ steps."+k+".outcome }}" for k in keys),
    }
    for key,value in values.items():
        s,n=re.subn(r"          "+key+r": '.*'", "          "+key+": '"+value+"'",s)
        require(n==1, f"missing original mandatory {key} aggregation")
        s,n=re.subn(r'test "\$'+key+r'" = \'.*\'', 'test "$'+key+'" = \''+" ".join(["success"]*len(keys))+"\'",s)
        require(n==1, f"missing original mandatory {key} success check")
    return s

def inverse(template, manifest):
    header,c1,c2,h1,h2=partitions(template)
    groups_now=groups(template)
    r111,r113,r118=(groups_now[k] for k in ("r111_parent","r113_parent","r118_parent"))
    c1_block=marker(c1,"C1_R111")
    a=c1_block.index("      - name: Restore exact previously released R111 source")
    b=c1_block.index("      - name: Verify exact relocated R111 preceding probe artifact",a)
    bootstrap=c1_block[a:b]
    c1=replacement(c1,c1_block,"")
    c2=replacement(c2,marker(c2,"C2_R113"),"")
    c1=replacement(c1,CALIBRATION+"        id: history_setup\n",CALIBRATION)
    c2=replacement(c2,CALIBRATION+"        id: history_setup\n",CALIBRATION)
    h1=replacement(h1,marker(h1,"PRIMARY_RESTORE_R106"),bootstrap+r111)
    h1=replacement(h1,marker(h1,"PRIMARY_R118"),"")
    h2=replacement(h2,MARKER_LEGACY,r118+r113)
    h1=outcome_strings(h1,manifest["original_groups_by_job"]["verify_history"])
    h2=outcome_strings(h2,manifest["original_groups_by_job"]["verify_history_legacy"])
    a=h2.index("      - name: Exact read-only shared summary scope")
    b=h2.index("      - name: Exact r135_parent source",a)
    p=h2[a:b]
    # Only the additive, marked code-neutral R141 comparison can be removed.
    extra=re.search(r"^          # R141_CURRENT_PARITY_BEGIN\n[\s\S]*?^          # R141_CURRENT_PARITY_END\n",p,re.M)
    require(extra is not None and digest(extra.group(0))==manifest["additive_parity_sha256"],"current parity block changed")
    p=replacement(p,extra.group(0),"")
    p=re.sub(r"HEAD(\^+)(?=\s|$)", lambda m:"HEAD"+m.group(1)[1:],p)
    h2=h2[:a]+p+h2[b:]
    header=replacement(header,NEW_NAME,BASE_NAME)
    result="  ".join([header,c1,c2,h1,h2])
    return (result.replace(f"ref: '{CANDIDATE}'",f"ref: '{BASE}'")
                  .replace(f'test "$(git rev-parse HEAD)" = \'{CANDIDATE}\'',f'test "$(git rev-parse HEAD)" = \'{BASE}\'')
                  .replace(f'test "$(git rev-parse HEAD^{{tree}})" = \'{TREE}\'',f'test "$(git rev-parse HEAD^{{tree}})" = \'{BASE_TREE}\'')
                  .replace(f'test "$(git rev-parse HEAD^)" = \'{BASE}\'',f'test "$(git rev-parse HEAD^)" = \'{BASE_PARENT}\'')
                  .replace("fetch-depth: 33","fetch-depth: 32"))

def audit(workflow, manifest, candidate, tree):
    template=normalize_identity(workflow,candidate,tree)
    require(digest(template)==manifest["approved_template_sha256"],"approved workflow template differs")
    require(template.count("runs-on: ubuntu-24.04")==4 and template.count("timeout-minutes: 40")==4,"runner or hard-limit changed")
    g=groups(template)
    actual_group_hashes={k:digest(v) for k,v in g.items()}
    require(actual_group_hashes==manifest["group_sha256"],"historical body changed")
    require(per_job_groups(template)==manifest["approved_groups_by_job"],"whole-group allocation changed")
    actual_commands={k:[digest(x) for x in v] for k,v in current_commands(template).items()}
    require(actual_commands==manifest["current_command_sha256_by_job"],"current real browser commands changed")
    actual_timeout=Counter(digest(x) for x in timeouts(template))
    expected=Counter(manifest["old_timeout_sha256_counts"])
    expected[digest(EXTRA_TIMEOUT)]+=1
    require(actual_timeout==expected,"literal timeout multiset changed")
    reconstructed=inverse(template,manifest)
    require(digest(reconstructed)==manifest["original_workflow_sha256"],"full inverse does not equal released R135 workflow")
    return {"original_inverse_exact":True,"groups":len(g),"real_current_commands":sum(map(len,actual_commands.values())),
            "original_timeouts":sum(manifest["old_timeout_sha256_counts"].values()),"current_timeouts":len(timeouts(template)),
            "jobs":len(JOBS),"hard_limit_minutes":40,"historical_group_allocation":per_job_groups(template)}

def self_test(workflow, manifest, candidate, tree):
    changes=[
        ("hard limit", "timeout-minutes: 40", "timeout-minutes: 41"),
        ("line endings", "\n", "\r\n"),
        ("skip original timeout", "timeout 240s xvfb-run", "timeout 239s xvfb-run"),
        ("alter original group", 'HISTORY r111_parent actual browser start', 'HISTORY r111_parent changed'),
        ("alter frozen R77", 'timeout 480s node --import tsx scripts/verify-ai-arcanist-q-lethal.mjs', 'timeout 479s node --import tsx scripts/verify-ai-arcanist-q-lethal.mjs'),
        ("alter exact parent", f'test "$(git rev-parse HEAD^)" = \'{BASE}\'',f'test "$(git rev-parse HEAD^)" = \'{BASE_PARENT}\''),
        ("wrong exact restoration", "R141 exact R118 preceding source and artifact ready","R141 unverified source"),
        ("drop required history result", 'test "$HISTORY_OUTCOME" = success', 'true'),
    ]
    for name,a,b in changes:
        require(a in workflow, f"mutation {name} unavailable")
        try:
            audit(workflow.replace(a,b,1),manifest,candidate,tree)
        except AuditError:
            continue
        raise AuditError(f"negative self-test accepted {name}")
    return len(changes)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("workflow",type=Path)
    a.add_argument("--manifest",type=Path,default=Path(__file__).with_name("validation-layout-r141.json"))
    a.add_argument("--candidate",required=True)
    a.add_argument("--tree",required=True)
    a.add_argument("--self-test",action="store_true")
    args=a.parse_args()
    data=json.loads(args.manifest.read_text(encoding="utf-8"))
    workflow=args.workflow.read_bytes().decode("utf-8")
    result=audit(workflow,data,args.candidate,args.tree)
    if args.self_test:
        result["negative_mutations_rejected"]=self_test(workflow,data,args.candidate,args.tree)
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=="__main__":
    main()
