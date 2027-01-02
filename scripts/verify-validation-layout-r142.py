#!/usr/bin/env python3
"""Exact static R135 -> R142 validation-layout audit (not a test runner).

The reviewed manifest is deliberately fixed. A new feature/gate/layout must
receive its own reviewed reference and audit; this is never a release waiver.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

JOBS=("verify_candidate","verify_candidate_legacy","verify_history","verify_history_legacy")
RELEASE="23483add131e7d4eb241b1f13dd25be63d6cf137"
RELEASE_TREE="394f0115fe9d3b250683ce01448f17b6533f6afb"
PARENT="844cc98dcb15ba9f328c9f61c7b4ccfe51d5b2a1"
COMMIT_MARK="__R142_CANDIDATE__"
TREE_MARK="__R142_TREE__"
OLD_NAME="R135 exact visible hovered enemy tower range margin full verification"
NEW_NAME="R142 measured skew lossless four-job validation capacity maintenance"
CALIBRATION="      - name: Calibrate actual headed focus loss using standard Chromium and Xvfb\n"
ADDED_TIMEOUT='          timeout 180s node --import tsx scripts/verify-wave-rule-parity.mjs "$RUNNER_TEMP/r142-parent"'

class InvalidLayout(ValueError):
    """Workflow differs from approved frozen reference."""

def verify(condition,reason):
    if not condition:
        raise InvalidLayout(reason)

def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def sections(text):
    parts=re.split(r"^  (?=verify_[a-z_]+:)",text,flags=re.M)
    verify(len(parts)==5 and [p.splitlines()[0] for p in parts[1:]]==[k+":" for k in JOBS],"four exact jobs in original order required")
    return parts

def group_map(text):
    result={}
    for match in re.finditer(r"^      - name: Exact (r\d+_parent) source and bounded production build$",text,re.M):
        name=match[1]
        verify(name not in result,"duplicate historical group: "+name)
        start=match.start()
        boundaries=list(re.finditer(r"^      (?:- name: |# R142_)",text[start:],re.M))
        verify(len(boundaries)>=3,"incomplete historical group: "+name)
        result[name]=text[start:start+boundaries[2].start()]
    return result

def allocation(text):
    return {name:list(group_map(part)) for name,part in zip(JOBS,sections(text)[1:])}

def current_commands(text):
    return {name:[line for line in part.splitlines() if re.match(r"^\s+timeout.*--url http://127\.0\.0\.1:3165/",line)]
            for name,part in zip(JOBS[:2],sections(text)[1:3])}

def timeout_lines(text):
    return [line for line in text.splitlines() if re.match(r"^\s+timeout\s",line)]

def replace_once(text,old,new):
    verify(text.count(old)==1,"missing or duplicate inverse marker: "+old[:90])
    return text.replace(old,new,1)

def marked(text,key):
    start=f"      # R142_{key}_BEGIN\n"
    end=f"      # R142_{key}_END\n"
    verify(text.count(start)==text.count(end)==1,"invalid relocation marker: "+key)
    a=text.index(start)
    return text[a:text.index(end,a)+len(end)]

def canonical(text,commit,tree):
    verify(re.fullmatch("[0-9a-f]{40}",commit) and re.fullmatch("[0-9a-f]{40}",tree),"exact identifiers required")
    verify(text.count(f"ref: '{commit}'")==4,"four exact candidate checkouts required")
    verify(text.count(f'test "$(git rev-parse HEAD^)" = \'{RELEASE}\'')==4,"wrong expected released parent")
    return (text.replace(f"ref: '{commit}'",f"ref: '{COMMIT_MARK}'")
                .replace(f'test "$(git rev-parse HEAD)" = \'{commit}\'',f'test "$(git rev-parse HEAD)" = \'{COMMIT_MARK}\'')
                .replace(f'test "$(git rev-parse HEAD^{{tree}})" = \'{tree}\'',f'test "$(git rev-parse HEAD^{{tree}})" = \'{TREE_MARK}\''))

def restore_aggregate(part,names):
    for key,suffix in (("BUILD_OUTCOMES","_build"),("HISTORY_OUTCOMES","")):
        values=" ".join("${{ steps."+name+suffix+".outcome }}" for name in names)
        part,n=re.subn(r"          "+key+r": '.*'","          "+key+": '"+values+"'",part)
        verify(n==1,"missing mandatory aggregate "+key)
        success=" ".join("success" for _ in names)
        part,n=re.subn(r'test "\$'+key+r'" = \'.*\'',f'test "${key}" = \'{success}\'',part)
        verify(n==1,"missing mandatory assertion "+key)
    return part

def inverse(template,manifest):
    head,c1,c2,h1,h2=sections(template)
    groups=group_map(template)
    c1=replace_once(c1,marked(c1,"C1_R118_R113"),"")
    c1=replace_once(c1,CALIBRATION+"        id: history_setup\n",CALIBRATION)
    h1=replace_once(h1,"      # R142_PRIMARY_R131_REMOVED\n",groups["r131_parent"])
    h2=replace_once(h2,marked(h2,"LEGACY_R131"),"")
    h2=replace_once(h2,"      # R142_LEGACY_R118_R113_REMOVED\n",groups["r118_parent"]+groups["r113_parent"])
    h1=restore_aggregate(h1,manifest["original_jobs"]["verify_history"])
    h2=restore_aggregate(h2,manifest["original_jobs"]["verify_history_legacy"])
    start=h2.index("      - name: Exact read-only shared summary scope")
    end=h2.index("      - name: Exact r135_parent source",start)
    parity=h2[start:end]
    addition=re.search(r"^          # R142_CURRENT_PARITY_BEGIN\n[\s\S]*?^          # R142_CURRENT_PARITY_END\n",parity,re.M)
    verify(addition is not None and sha(addition[0])==manifest["current_parity_sha256"],"additive code-neutral parity changed")
    parity=replace_once(parity,addition[0],"")
    # Only ancestor references are shifted (HEAD^{tree} remains exact).
    parity=re.sub(r"HEAD(\^+)(?=\s|$)",lambda m:"HEAD"+m[1][1:],parity)
    h2=h2[:start]+parity+h2[end:]
    head=replace_once(head,NEW_NAME,OLD_NAME)
    text="  ".join([head,c1,c2,h1,h2])
    return (text.replace(f"ref: '{COMMIT_MARK}'",f"ref: '{RELEASE}'")
                .replace(f'test "$(git rev-parse HEAD)" = \'{COMMIT_MARK}\'',f'test "$(git rev-parse HEAD)" = \'{RELEASE}\'')
                .replace(f'test "$(git rev-parse HEAD^{{tree}})" = \'{TREE_MARK}\'',f'test "$(git rev-parse HEAD^{{tree}})" = \'{RELEASE_TREE}\'')
                .replace(f'test "$(git rev-parse HEAD^)" = \'{RELEASE}\'',f'test "$(git rev-parse HEAD^)" = \'{PARENT}\'')
                .replace("fetch-depth: 33","fetch-depth: 32"))

def audit(workflow,manifest,commit,tree):
    text=canonical(workflow,commit,tree)
    verify(sha(text)==manifest["approved_template_sha256"],"approved workflow template bytes changed")
    verify(text.count("runs-on: ubuntu-24.04")==4 and text.count("timeout-minutes: 40")==4,"runner count/hard limit changed")
    groups={k:sha(v) for k,v in group_map(text).items()}
    verify(groups==manifest["historical_group_sha256"],"historical group bytes changed")
    verify(allocation(text)==manifest["approved_jobs"],"historical whole-group allocation changed")
    commands={k:[sha(line) for line in v] for k,v in current_commands(text).items()}
    verify(commands==manifest["current_command_sha256"],"current actual browser command order changed")
    counts=Counter(sha(line) for line in timeout_lines(text))
    expected=Counter(manifest["original_timeout_counts"])
    expected[sha(ADDED_TIMEOUT)]+=1
    verify(counts==expected,"old literal timeout multiset or additive parity changed")
    verify(sha(inverse(text,manifest))==manifest["released_workflow_sha256"],"complete inverse differs from released R135")
    return {"released_inverse_exact":True,"groups":len(groups),"original_current_commands":sum(map(len,commands.values())),
            "original_timeouts":sum(manifest["original_timeout_counts"].values()),"current_timeouts":len(timeout_lines(text)),
            "jobs":len(JOBS),"hard_limit_minutes":40,"allocation":allocation(text)}

def negative_checks(workflow,manifest,commit,tree):
    mutations=(
        ("hard limit","timeout-minutes: 40","timeout-minutes: 41"),
        ("line endings","\n","\r\n"),
        ("old timeout","timeout 240s xvfb-run","timeout 239s xvfb-run"),
        ("old group","HISTORY r113_parent actual browser start","HISTORY r113_parent changed"),
        ("R77 frozen proof","timeout 480s node --import tsx scripts/verify-ai-arcanist-q-lethal.mjs","timeout 479s node --import tsx scripts/verify-ai-arcanist-q-lethal.mjs"),
        ("expected parent",f'test "$(git rev-parse HEAD^)" = \'{RELEASE}\'',f'test "$(git rev-parse HEAD^)" = \'{PARENT}\''),
        ("R131 exact source","R142 exact R131 preceding source and artifact ready","unchecked source"),
        ("required group result",'test "$HISTORY_OUTCOMES" = \'success success\'',"true"),
    )
    for name,original,changed in mutations:
        verify(original in workflow,"missing test mutation "+name)
        try:
            audit(workflow.replace(original,changed,1),manifest,commit,tree)
        except InvalidLayout:
            pass
        else:
            raise InvalidLayout("negative mutation accepted: "+name)
    return len(mutations)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("workflow",type=Path)
    p.add_argument("--manifest",type=Path,default=Path(__file__).with_name("validation-layout-r142.json"))
    p.add_argument("--candidate",required=True)
    p.add_argument("--tree",required=True)
    p.add_argument("--self-test",action="store_true")
    args=p.parse_args()
    manifest=json.loads(args.manifest.read_text(encoding="utf-8"))
    workflow=args.workflow.read_bytes().decode("utf-8")
    result=audit(workflow,manifest,args.candidate,args.tree)
    if args.self_test:
        result["negative_mutations_rejected"]=negative_checks(workflow,manifest,args.candidate,args.tree)
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=="__main__":
    main()
