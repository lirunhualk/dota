"""Trusted hybrid keyboard cancellation while a minimap contact is still held."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,smooth,baseline):
    ctx=browser.new_context(viewport={'width':w,'height':h},has_touch=True,device_scale_factor=2)
    p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').tap();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').tap();p.get_by_test_id('start-game').tap();p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player')
        assert p.evaluate('document.pointerLockElement===null')
        p.get_by_test_id('pause-toggle').tap();expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        cv=p.get_by_test_id('battle-canvas');mm=p.get_by_test_id('minimap');banner=p.get_by_test_id('targeting-status')
        assert cv.evaluate('(e,cap)=>e.width===Math.round(e.getBoundingClientRect().width*cap)&&window.devicePixelRatio===2',1.35 if smooth else 2)
        box=mm.bounding_box();assert box
        def pos(fx,fy):
            v=(box['x']+box['width']*fx,box['y']+box['height']*fy);assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',v);return v
        ses=ctx.new_cdp_session(p)
        p.evaluate("""window.r96Input=[];for(const n of ['pointerdown','pointermove','pointerup','pointercancel','keydown','keyup','mousedown','mouseup','click'])document.addEventListener(n,e=>{if(e.isTrusted)window.r96Input.push({n,id:e.pointerId,type:e.pointerType,key:e.key,target:e.target?.dataset?.testid||'',x:e.clientX,y:e.clientY,ts:performance.now()})},true)""")
        def touch(kind,point=None):
            ses.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[] if point is None else [{'id':1,'x':point[0],'y':point[1],'radiusX':2,'radiusY':2,'force':1}]});p.wait_for_timeout(130)
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot()')
        def dist(a,b):return math.hypot(a['x']-b['x'],a['y']-b['y'])
        def key(k):p.keyboard.press(k);p.wait_for_timeout(100)
        def aim(mode):expect(banner).to_contain_text('攻击移动 A' if mode=='a' else '强制移动 M')
        def exact_order(state,mode,fx,fy):
            q=state['order'];assert q['type']==('attackMove' if mode=='a' else 'move') and not q.get('targetId'),q
            assert abs(q['destination']['x']-3200*fx)<40 and abs(q['destination']['y']-2200*fy)<40,q
        cv.focus();key('h');initial=snap();assert initial['order']['type']=='hold';rows=[]
        for mode,interruption in [('a','s'),('a','h'),('a','q'),('a','Escape'),('m','s')]:
            cv.focus();key('h');expect(banner).to_have_count(0);start=snap();assert start['order']['type']=='hold'
            key(mode);aim(mode)
            p.evaluate('window.r96Input=[]')
            touch('touchStart',pos(.36,.38));touch('touchMove',pos(.58,.55));held=snap()
            assert held['order']==start['order'] and dist(held['camera'],start['camera'])<2
            key(interruption)
            if interruption=='q':expect(banner).to_contain_text('贯风箭')
            else:expect(banner).to_have_count(0)
            interrupted=snap();assert interrupted['order']['type']==('idle' if interruption=='s' else 'hold')
            key(mode);aim(mode);rearmed=snap();assert rearmed['order']==interrupted['order']
            touch('touchMove',pos(.69,.63));pre_end=snap();assert pre_end['order']==interrupted['order']
            touch('touchEnd');ended=snap();pending=banner.count()!=0;events=p.evaluate('window.r96Input')
            assert all(v['tick']==initial['tick'] and v['player']==initial['player'] and dist(v['camera'],start['camera'])<2 for v in (held,interrupted,rearmed,pre_end,ended))
            presses=[e['key'] for e in events if e['n']=='keydown'];assert presses==[interruption,mode],(presses,events)
            down=next(e for e in events if e['n']=='pointerdown' and e['type']=='touch');up=next(e for e in events if e['n']=='pointerup' and e['type']=='touch')
            assert down['id']==up['id'] and down['target']==up['target']=='minimap' and down['ts']<up['ts']
            positive=baseline and mode=='a' and interruption in ('s','h','q')
            if positive:
                exact_order(ended,mode,.69,.63);assert not pending
            else:
                assert ended['order']==interrupted['order'] and pending,(mode,interruption,interrupted['order'],ended['order'],pending,events)
            # The new deliberate touch, not the interrupted contact, commits the rearmed command.
            if not pending:key(mode);aim(mode)
            touch('touchStart',pos(.45,.42));touch('touchMove',pos(.61,.59));fresh_held=snap();assert fresh_held['order']==ended['order']
            touch('touchEnd');fresh=snap();exact_order(fresh,mode,.61,.59);expect(banner).to_have_count(0)
            assert fresh['tick']==initial['tick'] and fresh['player']==initial['player'] and dist(fresh['camera'],start['camera'])<2
            rows.append({'mode':mode,'interruption':interruption,'held':held['order'],'interrupted':interrupted['order'],'rearmed':rearmed['order'],'staleRelease':ended['order'],'pending':pending,'freshRelease':fresh['order'],'cameraDrift':dist(fresh['camera'],start['camera']),'events':events})
        assert not errors,errors
        return {'viewport':[w,h],'quality':'smooth' if smooth else 'crisp','baseline':baseline,'cases':rows,'nativeTick':initial['tick'],'actorUnchanged':True,'errors':errors}
    finally:ctx.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--baseline',action='store_true');ap.add_argument('--smooth',action='store_true');a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=='__main__':main()
