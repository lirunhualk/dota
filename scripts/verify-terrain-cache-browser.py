"""Paired real Chromium terrain pixels and active frame submission cost.
No injected game state: native seed/time, actual camera and keyboard input.
"""
import argparse,json,statistics
from playwright.sync_api import sync_playwright,expect

SIZES=[(1368,912,1),(1024,768,2),(390,844,1)]
# Frozen before candidate: all static terrain digests match, stable terrain
# drawing calls <=30% parent, median submission cost <=95%, and each moving
# viewport median <=110% parent. Three reciprocal paired samples per size.
GATES={'stableCallsRatio':.30,'stableCostRatio':.95,'movingCostRatio':1.10}
INSTRUMENT=r'''(() => {
 const proto=CanvasRenderingContext2D.prototype, results=[];let measuring=false, frame=null, capture=false, pixels=null;
 const battle=c=>c.canvas?.dataset?.testid==='battle-canvas';
 const terrainEnd=c=>{if(!frame?.terrain)return; frame.terrain=false; if(capture){
   const data=c.getImageData(0,0,c.canvas.width,c.canvas.height).data;
   // Snapshot just the opaque static ground, before dynamic units/effects.
   pixels={width:c.canvas.width,height:c.canvas.height,data:new Uint8Array(data)};capture=false;
 }};
 const wrap=(name,fn)=>{const old=proto[name];proto[name]=function(...args){return fn.call(this,old,args)}};
 wrap('clearRect',function(old,args){const main=battle(this);if(main)frame={start:performance.now(),terrain:true,calls:0,bases:0,cacheCopies:0};return old.apply(this,args)});
 for(const name of ['beginPath','stroke','fill','createLinearGradient','createRadialGradient','drawImage'])wrap(name,function(old,args){
   const main=battle(this), active=main&&frame?.terrain;
   if(active){frame.calls++;if(name==='createRadialGradient'&&args[5]===210)frame.bases++;}
   const result=old.apply(this,args);
   if(active&&name==='drawImage'){frame.cacheCopies++;terrainEnd(this);}
   else if(active&&name==='fill'&&frame.bases===2)terrainEnd(this);
   return result;
 });
 wrap('strokeRect',function(old,args){const result=old.apply(this,args); if(battle(this)&&frame&&args[2]===3200&&args[3]===2200){
   if(measuring){results.push({ms:performance.now()-frame.start,terrainCalls:frame.calls,cacheCopies:frame.cacheCopies});}frame=null;
 }return result});
 window.__terrainProbe={start(){results.length=0;measuring=true;},stop(){measuring=false;return results.slice();},capture(){pixels=null;capture=true;},pixel(){return pixels;}};
})()'''

# Time actual render submission without instrumenting every draw primitive,
# otherwise counting would itself exaggerate the savings from fewer calls.
TIMING=r'''(() => {
 const proto=CanvasRenderingContext2D.prototype, oldClear=proto.clearRect, oldStroke=proto.strokeRect;
 let start=null,measuring=false,results=[];
 proto.clearRect=function(...args){if(this.canvas?.dataset?.testid==='battle-canvas')start=performance.now();return oldClear.apply(this,args)};
 proto.strokeRect=function(...args){const result=oldStroke.apply(this,args);if(this.canvas?.dataset?.testid==='battle-canvas'&&args[2]===3200&&args[3]===2200&&start!==null){if(measuring)results.push({ms:performance.now()-start});start=null;}return result;};
 window.__terrainProbe={start(){results=[];measuring=true},stop(){measuring=false;return results.slice()}};
})()'''

def setup(browser,url,w,h,dpr,probe,tick=18000):
    page=browser.new_page(viewport={'width':w,'height':h},device_scale_factor=dpr);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.add_init_script(probe);page.goto(url,wait_until='networkidle');page.get_by_test_id('hero-ranger').click();page.get_by_test_id('start-game').click();page.wait_for_function('window.__TRILANE_TEST__.snapshot()?.pointerLocked')
    page.keyboard.press('p');expect(page.get_by_test_id('pause-toggle')).to_contain_text('继续');page.keyboard.press('Escape');page.wait_for_function('document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked')
    page.evaluate('tick=>{const s=window.__TRILANE_TEST__.snapshot();window.__TRILANE_TEST__.advanceSeconds((tick-s.tick)/30);}',tick)
    s=page.evaluate('window.__TRILANE_TEST__.snapshot()');assert s['tick']==tick and s['status']=='playing' and s['player']['alive'],s
    return page,errors

def map_click(page,x,y):
    mm=page.get_by_test_id('minimap');box=mm.bounding_box();assert box;point=(box['x']+x/3200*box['width'],box['y']+y/2200*box['height']);assert mm.evaluate('(e,p)=>document.elementFromPoint(p[0],p[1])===e',point),(point,box);page.mouse.click(*point);page.wait_for_timeout(160)

def snap(page):return page.evaluate('window.__TRILANE_TEST__.snapshot()')
def stats(rows):
    assert len(rows)>=35,len(rows)
    return {'frames':len(rows),'medianMs':statistics.median(r['ms'] for r in rows),'p95Ms':sorted(r['ms'] for r in rows)[int(len(rows)*.95)-1]}

def perf(page):
    map_click(page,1600,1090);page.get_by_test_id('battle-canvas').focus();page.keyboard.press('p');expect(page.get_by_test_id('pause-toggle')).to_contain_text('暂停');page.wait_for_timeout(300)
    stable=[];moving=[]
    for _ in range(3):
        map_click(page,1600,1090);page.get_by_test_id('battle-canvas').focus();page.wait_for_timeout(220);before=snap(page);page.evaluate('__terrainProbe.start()');page.wait_for_timeout(1500);rows=page.evaluate('__terrainProbe.stop()');after=snap(page)
        assert abs(after['camera']['x']-before['camera']['x'])<.1 and abs(after['camera']['y']-before['camera']['y'])<.1,(before['camera'],after['camera']);assert after['tick']>before['tick']+10
        stable.append(stats(rows));
        # Actual continuous keyboard panning along the same reversible route.
        page.evaluate('__terrainProbe.start()');x0=snap(page)['camera']['x'];page.keyboard.down('ArrowRight');page.wait_for_timeout(420);page.keyboard.up('ArrowRight');x1=snap(page)['camera']['x'];page.keyboard.down('ArrowLeft');page.wait_for_timeout(420);page.keyboard.up('ArrowLeft');x2=snap(page)['camera']['x'];page.keyboard.down('ArrowRight');page.wait_for_timeout(420);page.keyboard.up('ArrowRight');page.keyboard.down('ArrowLeft');page.wait_for_timeout(420);page.keyboard.up('ArrowLeft');rows=page.evaluate('__terrainProbe.stop()')
        assert x1-x0>180 and x1-x2>180,(x0,x1,x2);moving.append(stats(rows))
    return {'stable':stable,'moving':moving,'stableMs':statistics.median(x['medianMs'] for x in stable),'movingMs':statistics.median(x['medianMs'] for x in moving)}

def capture(page):
    page.evaluate('__terrainProbe.capture()');page.wait_for_function('__terrainProbe.pixel()!==null');# Avoid serializing huge arrays back to Python.
    return page.evaluate('''async()=>{const p=__terrainProbe.pixel(),bytes=new Uint8Array(p.data),sha=await crypto.subtle.digest('SHA-256',bytes);return {width:p.width,height:p.height,sha:Array.from(new Uint8Array(sha)).map(x=>x.toString(16).padStart(2,'0')).join('')}}''')

def pixels(page,w,h):
    # Exact static draw content at same fixed actual native state, stable path,
    # real camera jump to the clamped map edge, and actual viewport resize.
    map_click(page,1600,1090);page.wait_for_timeout(240);base=capture(page)
    # Native visible entities/effects and intent remain independent of terrain.
    before=snap(page);page.evaluate('()=>window.__TRILANE_TEST__.advanceSeconds(7/30)');page.wait_for_timeout(160);dynamic=capture(page);after=snap(page);assert after['tick']==before['tick']+7 and after['camera']==before['camera'];assert dynamic==base,(dynamic,base)
    page.get_by_test_id('battle-canvas').focus();page.keyboard.down('ArrowLeft');page.keyboard.down('ArrowUp');page.wait_for_function('([x,y])=>{const c=window.__TRILANE_TEST__.snapshot().camera;return Math.abs(c.x-x)<.01&&Math.abs(c.y-y)<.01}',arg=[w/2,h/2],timeout=6000);page.keyboard.up('ArrowLeft');page.keyboard.up('ArrowUp');page.wait_for_timeout(240);edge=capture(page);assert edge['sha']!=base['sha'];cam=snap(page)['camera'];assert abs(cam['x']-w/2)<.01 and abs(cam['y']-h/2)<.01,cam
    resized={'width':w-32,'height':h-48};page.set_viewport_size(resized);page.wait_for_timeout(250);resize=capture(page);assert resize['width']!=edge['width'] and resize['height']!=edge['height']
    return {'static':base,'dynamic':dynamic,'edge':edge,'resize':resize}

def scenario(browser,url,w,h,dpr):
    page,errors=setup(browser,url,w,h,dpr,TIMING)
    try:report=perf(page);assert not errors,errors
    finally:page.close()
    page,errors=setup(browser,url,w,h,dpr,INSTRUMENT)
    try:
        map_click(page,1600,1090);page.get_by_test_id('battle-canvas').focus();page.wait_for_timeout(250)
        page.evaluate('__terrainProbe.start()');page.wait_for_timeout(800);stationary=page.evaluate('__terrainProbe.stop()');assert len(stationary)>=15
        page.evaluate('__terrainProbe.start()');page.keyboard.down('ArrowRight');page.wait_for_timeout(540);page.keyboard.up('ArrowRight');sweep=page.evaluate('__terrainProbe.stop()');assert len(sweep)>=10
        report.update({'stableCalls':statistics.mean(x['terrainCalls'] for x in stationary),'stableCopyFraction':statistics.mean(x['cacheCopies'] for x in stationary),'movingCalls':statistics.mean(x['terrainCalls'] for x in sweep),'movingCopyFraction':statistics.mean(x['cacheCopies'] for x in sweep)})
        report['pixels']=pixels(page,w,h);assert not errors,errors
    finally:page.close()
    return report

def resolution_cap(browser,url,expect_cache):
    # Change real Chromium DPR at runtime. At more than four Mi pixels the
    # candidate must use original direct drawing, then recover under cap.
    # Early deterministic native tick has real units but no transient combat
    # visuals; compare the entire paused painted scene as well as terrain.
    page,errors=setup(browser,url,1368,912,1,INSTRUMENT,tick=30)
    try:
        map_click(page,600,1750);page.wait_for_timeout(220)
        def measure():
            page.evaluate('__terrainProbe.start()');page.wait_for_timeout(650);r=page.evaluate('__terrainProbe.stop()');assert len(r)>=12
            return statistics.mean(x['cacheCopies'] for x in r)
        def full():
            view=snap(page);cv=page.get_by_test_id('battle-canvas');r=cv.bounding_box();p=view['player']['position'];xy=(r['x']+r['width']/2+p['x']-view['camera']['x'],r['y']+r['height']/2+p['y']-view['camera']['y']);assert cv.evaluate('(e,p)=>document.elementFromPoint(p[0],p[1])===e',xy),(xy,view['camera'],p)
            return cv.evaluate("""async c=>{const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,sha=await crypto.subtle.digest('SHA-256',new Uint8Array(d));return {width:c.width,height:c.height,sha:Array.from(new Uint8Array(sha)).map(x=>x.toString(16).padStart(2,'0')).join('')}}""")
        low=measure();assert low>=.9 if expect_cache else low==0,low
        digests={'dpr1':full()};cdp=page.context.new_cdp_session(page)
        cdp.send('Emulation.setDeviceMetricsOverride',{'width':1368,'height':912,'deviceScaleFactor':2,'mobile':False});page.wait_for_function("devicePixelRatio===2 && document.querySelector('[data-testid=battle-canvas]').width*document.querySelector('[data-testid=battle-canvas]').height>4194304");map_click(page,600,1750);page.wait_for_timeout(250)
        high=measure();assert high==0,high;digests['overCapDpr2']=full()
        cdp.send('Emulation.setDeviceMetricsOverride',{'width':1024,'height':768,'deviceScaleFactor':2,'mobile':False});page.wait_for_function("innerWidth===1024 && devicePixelRatio===2 && document.querySelector('[data-testid=battle-canvas]').width===2048");map_click(page,600,1750);page.wait_for_timeout(250)
        restored=measure();assert restored>=.9 if expect_cache else restored==0,restored;digests['underCapDpr2']=full()
        assert not errors,errors;return {'copies':[low,high,restored],'fullScenePixels':digests}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--chromium',required=True);p.add_argument('--parent-url');p.add_argument('--baseline',action='store_true');a=p.parse_args()
    with sync_playwright() as pl:
        browser=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            ratios=[];moving=[]
            for i,(w,h,dpr) in enumerate(SIZES):
                if a.baseline:
                    old=scenario(browser,a.url,w,h,dpr);assert old['stableCalls']>=20 and old['stableCopyFraction']==0;print(json.dumps({'baseline':True,'viewport':[w,h,dpr],'parent':old}),flush=True);continue
                assert a.parent_url
                # Alternate parent/candidate order across frozen viewports.
                if i%2:trial=scenario(browser,a.url,w,h,dpr);old=scenario(browser,a.parent_url,w,h,dpr)
                else:old=scenario(browser,a.parent_url,w,h,dpr);trial=scenario(browser,a.url,w,h,dpr)
                ratio=trial['stableMs']/max(.001,old['stableMs']);mr=trial['movingMs']/max(.001,old['movingMs']);cr=trial['stableCalls']/old['stableCalls'];ratios.append(ratio);moving.append(mr)
                result={'baseline':False,'viewport':[w,h,dpr],'parent':old,'candidate':trial,'stableCostRatio':ratio,'movingCostRatio':mr,'stableCallsRatio':cr,'pixelEqual':old['pixels']==trial['pixels']}
                print(json.dumps(result),flush=True)
                assert old['pixels']==trial['pixels'],result;assert cr<=GATES['stableCallsRatio'],result
                assert trial['movingCalls']>15,result
            if not a.baseline:
                old_cap=resolution_cap(browser,a.parent_url,False);trial_cap=resolution_cap(browser,a.url,True);print(json.dumps({'parentCap':old_cap,'candidateCap':trial_cap,'fullSceneEqual':old_cap['fullScenePixels']==trial_cap['fullScenePixels']}),flush=True);assert old_cap['fullScenePixels']==trial_cap['fullScenePixels'];summary={'gates':GATES,'medianStableCostRatio':statistics.median(ratios),'movingCostRatios':moving,'stableCostRatios':ratios};print(json.dumps(summary),flush=True)
                assert statistics.median(ratios)<=GATES['stableCostRatio'] and max(moving)<=GATES['movingCostRatio'],summary
        finally:browser.close()
if __name__=='__main__':main()
