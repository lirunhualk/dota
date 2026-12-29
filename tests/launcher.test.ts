import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createServer} from "node:http";
import {once} from "node:events";
import test from "node:test";
import {findFreePort,isGamePage,waitForGamePage} from "../scripts/launch-game.mjs";

const html='<main data-testid="main-menu"><button data-testid="start-game">Start</button></main>';

test("launcher skips occupied ports without contacting their HTTP server",async()=>{
  let requests=0;
  const server=createServer((_req,res)=>{requests++;res.end(html);});
  server.listen(0,"127.0.0.1");await once(server,"listening");
  try{
    const address=server.address();assert.ok(address&&typeof address!=="string");
    await assert.rejects(findFreePort(address.port,1),/No available/);
    const chosen=await findFreePort(address.port,12);
    assert.ok(chosen>address.port&&chosen<=address.port+11);
    assert.equal(requests,0);
  }finally{server.close();await once(server,"close");}
});

test("page readiness rejects unrelated HTTP 200 and waits for actual game menu",async()=>{
  let requests=0;
  const server=createServer((_req,res)=>{
    requests++;
    res.setHeader("content-type","text/html");
    if(requests===1)res.end("<h1>Another local application</h1>");
    else if(requests===2)res.end('<main data-testid="main-menu">Compiling...</main>');
    else res.end(html);
  });
  server.listen(0,"127.0.0.1");await once(server,"listening");
  try{
    const address=server.address();assert.ok(address&&typeof address!=="string");
    assert.equal(isGamePage("<title>Game</title>"),false);
    assert.equal(isGamePage(html),true);
    await waitForGamePage(`http://127.0.0.1:${address.port}/`,()=>true,3000);
    assert.ok(requests>=3);
  }finally{server.close();await once(server,"close");}
});

test("readiness times out on wrong content and rejects dead child; cmd uses readiness launcher",async()=>{
  const server=createServer((_req,res)=>{
    res.setHeader("content-type","text/html");res.end("<h1>Wrong page</h1>");
  });
  server.listen(0,"127.0.0.1");await once(server,"listening");
  try{
    const address=server.address();assert.ok(address&&typeof address!=="string");
    const url=`http://127.0.0.1:${address.port}/`;
    await assert.rejects(waitForGamePage(url,()=>false,1000),/exited/);
    await assert.rejects(waitForGamePage(url,()=>true,100),/timeout/);
  }finally{server.close();await once(server,"close");}
  const cmd=await readFile(new URL("../play.cmd",import.meta.url),"utf8");
  assert.match(cmd,/node scripts\\launch-game\.mjs/);
  assert.doesNotMatch(cmd,/Start-Sleep/);
});
