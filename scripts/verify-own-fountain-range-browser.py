"""Actual native shrine purchase/recovery boundary and own terrain range cue."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
CORE={'x':245,'y':1970};ENEMY={'x':2955,'y':230};R=360
def scenario(b,url,w,h,smooth,baseline):
    ctx=b.new_context(viewport={'width':w,'height':h},device_scale_factor=2,has_touch=True);p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').tap();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').tap();p.get_by_test_id('start-game').tap();p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player');assert p.evaluate('document.pointerLockElement===null')
        p.get_by_test_id('pause-toggle').tap();expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        c=p.get_by_test_id('battle-canvas');mm=p.get_by_test_id('minimap');shop=p.get_by_test_id('shop-access-state');banner=p.get_by_test_id('targeting-status')
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def d(q,center=CORE):return math.hypot(q['x']-center['x'],q['y']-center['y'])
        def tick(sec):
            a=snap();p.evaluate('s=>window.__TRILANE_TEST__.advanceSeconds(s,true)',sec);p.wait_for_timeout(160);z=snap()
            assert z['tick']-a['tick']==round(sec*30),(a['tick'],z['tick'],sec)
            return z
        def mapclick(x,y,button='left'):
            box=mm.bounding_box();xy=[box['x']+box['width']*x/3200,box['y']+box['height']*y/2200]
            assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy
            p.mouse.click(*xy,button=button);p.wait_for_timeout(160)
        def world_screen(pos,s):
            r=c.bounding_box();return [r['x']+r['width']/2+pos['x']-s['camera']['x'],r['y']+r['height']/2+pos['y']-s['camera']['y']]
        def hover(pos):
            xy=world_screen(pos,snap());xy=[round(v) for v in xy];assert c.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy
            p.mouse.move(*xy);p.wait_for_timeout(160);return xy
        def inspect_range(status):
            c.focus();p.keyboard.press('b');expect(shop).to_have_attribute('data-status',status)
            potion=p.get_by_test_id('buy-renewal_tonic')
            if status=='out-of-range':expect(potion).to_be_disabled()
            else:expect(potion).to_be_enabled()
            s=snap();gold=s['player']['gold'];text=shop.inner_text();p.keyboard.press('b');expect(shop).to_have_count(0)
            assert snap()['player']['gold']==gold
            return text
        def pixels(center,hostile=False):
            # Only a section of the actual circle, separated from spawn glow,
            # other circles and units. Sample spatial bins in exact CSS geometry.
            s=snap();r=c.bounding_box();a=world_screen(center,s);origin=[a[0]-r['x'],a[1]-r['y']]
            start=-85 if not hostile else 95;end=-55 if not hostile else 125
            return c.evaluate("""(cv,[o,start,end,hostile])=>{
              const r=cv.getBoundingClientRect(),sx=cv.width/r.width,sy=cv.height/r.height;
              const angles=Array.from({length:7},(_,i)=>(start+i*(end-start)/6)*Math.PI/180);
              const pts=angles.map(t=>[o[0]+360*Math.cos(t),o[1]+360*Math.sin(t)]);
              if(pts.some(([x,y])=>x<3||x>=r.width-3||y<3||y>=r.height-3||document.elementFromPoint(x+r.left,y+r.top)!==cv))throw Error(JSON.stringify({pts,r:[r.width,r.height],o}));
              const lx=Math.max(0,Math.floor((Math.min(...pts.map(p=>p[0]))-24)*sx)),ty=Math.max(0,Math.floor((Math.min(...pts.map(p=>p[1]))-24)*sy)),rx=Math.min(cv.width,Math.ceil((Math.max(...pts.map(p=>p[0]))+24)*sx)),by=Math.min(cv.height,Math.ceil((Math.max(...pts.map(p=>p[1]))+24)*sy));
              const im=cv.getContext('2d').getImageData(lx,ty,rx-lx,by-ty);let out={scale:sx,samples:0,green:0,bins:Array(6).fill(0),inside:0,outside:0,points:pts};
              for(let y=0;y<im.height;y++)for(let x=0;x<im.width;x++){
                const X=(lx+x+.5)/sx-o[0],Y=(ty+y+.5)/sy-o[1],rad=Math.hypot(X,Y),angle=Math.atan2(Y,X)*180/Math.PI;
                if(angle<start||angle>=end)continue;
                const i=(y*im.width+x)*4,[R,G,B]=[im.data[i],im.data[i+1],im.data[i+2]],green=R>=95&&R<180&&G>175&&B>130&&G-R>30&&G-B>15;
                if(Math.abs(rad-360)<=2){out.samples++;if(green){out.green++;out.bins[Math.floor((angle-start)/5)]++}}
                if(Math.abs(rad-340)<=2&&green)out.inside++;
                if(Math.abs(rad-380)<=2&&green)out.outside++;
              }return out;
            }""",[origin,start,end,hostile])
        initial=snap();assert initial['player']['alive'] and d(initial['player']['position'])<360 and initial['timeScale']==.5
        # Camera points at the actual top half of the own native boundary.
        mapclick(360,1680);s=snap();ring=pixels(CORE)
        # Actual canvas label glyph patch; no DOM overlay or hit obstruction.
        label=[CORE['x'],CORE['y']-360-14];xy=world_screen({'x':label[0],'y':label[1]},s)
        assert c.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy
        label_pixels=c.evaluate("""(cv,[x,y])=>{const r=cv.getBoundingClientRect(),sx=cv.width/r.width,sy=cv.height/r.height,l=Math.floor((x-r.left-44)*sx),t=Math.floor((y-r.top-15)*sy),rr=Math.ceil((x-r.left+44)*sx),bb=Math.ceil((y-r.top+4)*sy);
          if(l<0||t<0||rr>cv.width||bb>cv.height)throw Error('label crop');const im=cv.getContext('2d').getImageData(l,t,rr-l,bb-t);let n=0;for(let i=0;i<im.data.length;i+=4){let [R,G,B]=[im.data[i],im.data[i+1],im.data[i+2]];if(R>=95&&R<180&&G>175&&B>130&&G-R>30&&G-B>15)n++}return n}""",xy)
        if baseline:assert label_pixels==0,label_pixels
        else:assert label_pixels>=12*ring['scale']**2,label_pixels
        if baseline:assert ring['green']==0,(ring,w,h,smooth)
        else:assert ring['green']>=15*ring['scale']**2 and sum(v>0 for v in ring['bins'])>=5 and ring['inside']==0 and ring['outside']==0,ring
        # Opposing base's same radius is not added to this own-player display.
        mapclick(2840,520);enemy=pixels(ENEMY,True);assert enemy['green']==0,enemy
        mapclick(500,1780);assert '已进入' in inspect_range('in-range')
        c.focus();p.keyboard.press('r');p.wait_for_timeout(160);spent=snap();assert initial['player']['mana']-spent['player']['mana']==110
        restored=tick(1);stats=restored['player']['stats'];insideRate=stats['manaRegen']+.13*stats['maxMana']
        assert abs(restored['player']['mana']-spent['player']['mana']-insideRate)<1e-6,(restored['player']['mana'],spent['player']['mana'],insideRate)
        # Real E landing crosses the radius. This action does not use any
        # synthetic game-state or position injection.
        dest={'x':590,'y':1720};xy=hover(dest);p.keyboard.press('e');expect(banner).to_be_visible();p.wait_for_timeout(160);pre=snap();assert pre['abilityAim']['valid'];landing=pre['abilityAim']['position']
        p.mouse.click(*xy);expect(banner).to_have_count(0);p.wait_for_timeout(160);outside=snap()
        assert outside['player']['position']==landing and d(landing)>360 and pre['player']['mana']-outside['player']['mana']==45
        assert '尚未进入' in inspect_range('out-of-range')
        outside_after=tick(1);outsideRate=stats['manaRegen'];assert abs(outside_after['player']['mana']-outside['player']['mana']-outsideRate)<1e-6,(outside_after['player']['mana'],outside['player']['mana'],outsideRate)
        # Exact native ordinary movement toward core, no purchase or teleport.
        mapclick(245,1970,'right');moving=snap();assert moving['order']['type']=='move' and moving['player']['position']==outside_after['player']['position']
        reached=tick(1);assert d(reached['player']['position'])<360
        c.focus();p.keyboard.press('s');p.wait_for_timeout(140);stopped=snap();assert stopped['order']=={'type':'idle'} and '已进入' in inspect_range('in-range')
        # Cast actual W to ensure missing mana after returning. W remains native.
        me=stopped['player']['position'];mapclick(me['x']+40,me['y']-80);xy=hover({'x':me['x']+40,'y':me['y']-80});p.keyboard.press('w');expect(banner).to_be_visible();p.wait_for_timeout(160);preW=snap();assert preW['abilityAim']['valid']
        p.mouse.click(*xy);expect(banner).to_have_count(0);p.wait_for_timeout(160);spentW=snap();assert preW['player']['mana']-spentW['player']['mana']==85
        healed=tick(1);assert abs(healed['player']['mana']-spentW['player']['mana']-insideRate)<1e-6,(healed['player']['mana'],spentW['player']['mana'],insideRate)
        # Actual in-range purchase at fixed known 125 price, unchanged inventory/currency semantics.
        c.focus();p.keyboard.press('b');expect(shop).to_have_attribute('data-status','in-range');pot=p.get_by_test_id('buy-renewal_tonic');expect(pot).to_be_enabled();beforeBuy=snap();pot.click();p.wait_for_timeout(160);afterBuy=snap();assert beforeBuy['player']['gold']-afterBuy['player']['gold']==125 and beforeBuy['player']['inventory']==afterBuy['player']['inventory'] and beforeBuy['tick']==afterBuy['tick'];p.keyboard.press('b');expect(shop).to_have_count(0)
        assert not errors,errors
        print(json.dumps({'viewport':[w,h],'smooth':smooth,'baseline':baseline,'ownRing':ring,'labelPixels':label_pixels,'actualPurchaseCost':125,'enemyRing':enemy,'nativeRadius':360,'spawnDistance':d(initial['player']['position']),'outDistance':d(landing),'returnDistance':d(reached['player']['position']),'insideManaPerSecond':insideRate,'outsideManaPerSecond':outsideRate,'actualCosts':[110,45,85],'moveOrder':moving['order'],'tick':healed['tick'],'errors':errors},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--smooth',action='store_true');ap.add_argument('--baseline',action='store_true');a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844),(1368,500)]:scenario(b,a.url,w,h,a.smooth,a.baseline)
        finally:b.close()
