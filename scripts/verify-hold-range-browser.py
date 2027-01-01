"""Actual committed native H defense range cue, original A geometry and no pursuit."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,smooth,baseline):
    p=b.new_page(viewport={'width':1368,'height':912},device_scale_factor=2,has_touch=True);errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').tap();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').tap();p.get_by_test_id('start-game').tap();p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player');p.get_by_test_id('pause-toggle').tap();expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        c=p.get_by_test_id('battle-canvas');mm=p.get_by_test_id('minimap');banner=p.get_by_test_id('targeting-status')
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def tick(n):
            old=snap()['tick'];assert old<=n
            e=p.evaluate('n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]',n-old);assert snap()['tick']==n;p.wait_for_timeout(140);return e
        def mapxy(x,y):
            r=mm.bounding_box();return [r['x']+math.floor(x/3200*r['width']+.5),r['y']+math.floor(y/2200*r['height']+.5)]
        def pan(x,y):
            xy=mapxy(x,y);assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy);p.mouse.click(*xy);p.wait_for_timeout(170)
        def screen(pos,s):
            r=c.bounding_box();return [pos['x']-s['camera']['x']+r['width']/2,pos['y']-s['camera']['y']+r['height']/2]
        def pixels(center,radius,check_visible=True):
            return c.evaluate("""(cv,[o,rad,checkVisible])=>{const rect=cv.getBoundingClientRect(),sx=cv.width/rect.width,sy=cv.height/rect.height,start=-18,end=18;
              const pts=Array.from({length:7},(_,i)=>{const t=(start+i*(end-start)/6)*Math.PI/180;return [o[0]+rad*Math.cos(t),o[1]+rad*Math.sin(t)]});
              if(checkVisible&&pts.some(([x,y])=>x<4||x>=rect.width-4||y<4||y>=rect.height-4||document.elementFromPoint(x+rect.left,y+rect.top)!==cv))throw Error(JSON.stringify({pts,rect:[rect.width,rect.height],o,rad}));
              const l=Math.max(0,Math.floor((Math.min(...pts.map(p=>p[0]))-22)*sx)),t=Math.max(0,Math.floor((Math.min(...pts.map(p=>p[1]))-22)*sy)),rr=Math.min(cv.width,Math.ceil((Math.max(...pts.map(p=>p[0]))+22)*sx)),bb=Math.min(cv.height,Math.ceil((Math.max(...pts.map(p=>p[1]))+22)*sy));
              const im=cv.getContext('2d').getImageData(l,t,rr-l,bb-t),out={scale:sx,hold:0,aim:0,holdBins:Array(6).fill(0),aspread:0,inner:0,outer:0,samples:0};
              for(let y=0;y<im.height;y++)for(let x=0;x<im.width;x++){const X=(l+x+.5)/sx-o[0],Y=(t+y+.5)/sy-o[1],d=Math.hypot(X,Y),angle=Math.atan2(Y,X)*180/Math.PI;if(angle<start||angle>=end)continue;
                const i=(y*im.width+x)*4,[R,G,B]=[im.data[i],im.data[i+1],im.data[i+2]],H=R<160&&G>175&&B>150&&G-B>8&&G-R>35,A=R<155&&G>175&&B>175&&B-G>=0&&B-R>35;
                if(Math.abs(d-rad)<=2.5){out.samples++;if(H){out.hold++;out.holdBins[Math.floor((angle-start)/6)]++}if(A)out.aim++;}
                if(Math.abs(d-rad+18)<=2&&H)out.inner++;if(Math.abs(d-rad-18)<=2&&H)out.outer++;
              }return out}""",[center,radius,check_visible])
        tick(30);assert mm.bounding_box()['width']==204;p.mouse.click(*mapxy(1460,1160),button='right');p.wait_for_timeout(150)
        d=snap()['order']['destination'];assert abs(d['x']-1458.8235294117646)<1e-6 and abs(d['y']-1161.9718309859154)<1e-6
        tick(255);c.focus();p.keyboard.press('s');p.wait_for_timeout(170);idle=snap();assert idle['order']=={'type':'idle'}
        p.set_viewport_size({'width':w,'height':h});p.wait_for_timeout(170)
        me=idle['player']['position'];pan(me['x']+160,me['y']);p.wait_for_timeout(160);base=snap();o=screen(me,base)
        assert 0<o[0]<w and 0<o[1]<h
        # Actual A native ground guide with pointer genuinely on map (no enemy
        # hover), not a new state or order. Reference exact self body range.
        c.focus();p.keyboard.press('a');expect(banner).to_contain_text('攻击移动');p.wait_for_timeout(170);a=snap();guide=a['attackAim'];assert guide and guide['status']=='ground'
        radius=guide['centerRange'];assert radius==guide['bodyRange']==a['player']['stats']['attackRange']+25,(guide,a['player']['stats'])
        p1=pixels(o,radius);assert p1['aim']>=20*p1['scale']**2,p1
        p.keyboard.press('Escape');expect(banner).to_have_count(0);p.wait_for_timeout(180);before=pixels(o,radius)
        assert p1['aim']>before['aim']+20*before['scale']**2 and snap()['order']=={'type':'idle'}
        c.focus();p.keyboard.press('h');p.wait_for_timeout(180);h0=snap();assert h0['order']['type']=='hold'
        assert all(h0[k]==base[k] for k in ['player','camera','tick','time','timeScale'])
        held=pixels(o,radius)
        if baseline:assert held==before,(held,before)
        else:assert held['hold']>=before['hold']+20*held['scale']**2 and sum(n>m for n,m in zip(held['holdBins'],before['holdBins']))>=5 and held['inner']==before['inner'] and held['outer']==before['outer'],(held,before)
        p.keyboard.press('a');expect(banner).to_be_visible();p.wait_for_timeout(150);hA=snap();assert hA['order']==h0['order'] and pixels(o,radius)==p1
        p.keyboard.press('Escape');expect(banner).to_have_count(0);p.wait_for_timeout(150);assert pixels(o,radius)==held
        # Another actual pending skill (mouse over minimap, no world target)
        # suppresses the held range without changing native H.
        p.keyboard.press('q');expect(banner).to_contain_text('贯风箭');p.wait_for_timeout(150);assert snap()['order']==h0['order'] and pixels(o,radius)==before
        p.keyboard.press('Escape');expect(banner).to_have_count(0);p.wait_for_timeout(150);assert pixels(o,radius)==held
        p.keyboard.press('s');p.wait_for_timeout(150);assert snap()['order']=={'type':'idle'} and pixels(o,radius)==before
        # An actual new ordinary movement order replaces H and clears its range.
        p.keyboard.press('h');p.wait_for_timeout(150);assert pixels(o,radius)==held
        p.mouse.click(*mapxy(me['x']-220,me['y']),button='right');p.wait_for_timeout(180);assert snap()['order']['type']=='move' and snap()['player']['position']==me and pixels(o,radius)['hold']==before['hold']
        # Actual native H held at this exact same natural position, not a
        # synthetic target; observe real shot from the original seeded match.
        p.keyboard.press('h');e=tick(294);shot=snap();own=next(q['id'] for t in shot['scoreboard'] for q in t['rows'] if q['isPlayer'])
        attacks=[v for v in e if v['type']=='attack' and v['sourceId']==own];assert attacks and shot['order']['type']=='hold' and shot['player']['position']==me
        entity={q['id']:q for k in ['aiTactics','creepTactics','towerTactics','coreTactics'] for q in shot[k]};distances=[]
        for v in attacks:
            target=entity[v['targetId']];dist=math.hypot(v['sourcePosition']['x']-v['targetPosition']['x'],v['sourcePosition']['y']-v['targetPosition']['y'])
            assert dist<=radius+target['radius']+1e-6,(dist,target['radius'],radius);distances.append({'targetId':v['targetId'],'realCenterDistance':dist,'targetRadius':target['radius'],'atTick':v['tick']})
        assert any(x['targetId']=='hero-ember-3-8' for x in distances),distances
        # Natural enemy attacks eventually kill the stationary player; do not
        # alter HP/position, no artificial state. Stop on first actual death.
        dead=None
        for _ in range(90):
            v=p.evaluate('()=>{window.__TRILANE_TEST__.advanceSeconds(1,true);return window.__TRILANE_TEST__.snapshot(true)}')
            if not v['player']['alive']:dead=v;break
            assert v['player']['position']==me and v['order']['type']=='hold',(v['player']['position'],me,v['order'])
        assert dead and dead['playerDeathSource'],dead
        p.wait_for_timeout(180);expect(p.get_by_test_id('respawn-status')).to_be_visible()
        # Render guard clears a dead hero's H cue; still measure the original
        # world arc in the unchanged camera, allowing naturally moving units.
        deadPixels=pixels(o,radius,False)
        if not baseline:assert deadPixels['hold']<held['hold'],(deadPixels,held)
        assert not errors,errors
        print(json.dumps({'viewport':[w,h],'smooth':smooth,'baseline':baseline,'bodyRange':radius,'actor':me,'idle':before,'hold':held,'originalA':p1,'nativeAttacks':distances,'holdPositionUnchanged':True,'nativeDeathSource':dead['playerDeathSource'],'deadPixels':deadPixels,'errors':errors},ensure_ascii=False),flush=True)
    finally:p.close()
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--smooth',action='store_true');ap.add_argument('--baseline',action='store_true');a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,a.url,w,h,a.smooth,a.baseline)
        finally:b.close()
