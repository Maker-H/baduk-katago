const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const origin = process.env.DOJO_URL || 'http://127.0.0.1:8765';
const adjacent = point => {
  const [r,c] = point.split(',').map(Number);
  return [[r+1,c],[r-1,c],[r,c+1],[r,c-1]].map(p => p.join(','));
};
async function diagram(page) {
  const pairs = await page.locator('.vertex').evaluateAll(nodes =>
    nodes.map(n => [n.value,n.querySelector('.stone')?.classList.contains('b') ? 'b' :
      n.querySelector('.stone') ? 'w' : '.']));
  return new Map(pairs);
}
function group(board, target) {
  const stones = new Set([target]), free = new Set();
  for (const p of stones) {
    for (const q of adjacent(p)) {
      if (board.get(q) === board.get(target)) stones.add(q);
      if (board.get(q) === '.') free.add(q);
    }
  }
  return {stones,free};
}
async function inspectOutcome(page, target, lives, screenshot) {
  while (await page.locator('#next').isEnabled()) await page.locator('#next').click();
  const final = await diagram(page);
  if (lives) {
    assert.notEqual(final.get(target), '.');
    const {stones,free} = group(final,target);
    assert.equal([...free].filter(p => adjacent(p).every(q => stones.has(q))).length,2);
  } else {
    assert.equal(final.get(target), '.');
    assert.match(await page.locator('output').innerText(), /따냄/);
  }
  if (screenshot) await page.screenshot({path:screenshot,fullPage:true});
  while (await page.locator('#back').isEnabled()) await page.locator('#back').click();
  assert.equal(await page.locator('output').innerText(),'착수 전');
}
async function run() {
  const browser = await chromium.launch({channel:'chrome'});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(100000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    for (const goal of ['살리기','잡기']) {
      await page.goto(origin);
      await page.getByRole('combobox',{name:'주제',exact:true}).selectOption('사활');
      await page.getByRole('combobox',{name:'사활 목표'}).selectOption(goal);
      assert.equal(await page.getByRole('combobox',{name:'읽기 깊이'}).inputValue(),'1');
      await page.getByRole('button',{name:'문제 만들기',exact:true}).click();
      await page.waitForURL('**/p/*');
      assert.match(await page.locator('h1').innerText(),new RegExp('사활 '+goal));
      const url = page.url();
      const target = await page.locator('.board-wrap').getAttribute('data-target');
      const initial = await diagram(page);
      const {free} = group(initial,target);
      assert.equal(free.size,3);
      const centre = [...free].find(p => adjacent(p).filter(q => free.has(q)).length===2);
      assert.ok(centre);
      const outside = [...initial].find(([p,v]) => v==='.' && !free.has(p) &&
        adjacent(p).some(q=>initial.get(q)==='.'))[0];
      for (const p of [...free,outside]) {
        await page.goto(url);
        await page.locator('button[value="'+p+'"]').click();
        const correct = p===centre;
        assert.match(await page.locator('p[role=status]').innerText(), correct ? /정답입니다/ : /목표를 달성하는 첫 수가 아닙니다/);
        assert.equal(await page.locator('#replay h2').textContent(),correct?'풀이 재생':'오답 수순');
        await inspectOutcome(page,target,correct===(goal==='살리기'),p===outside ? '.runtime/life-'+goal+'-replay.png' : null);
        assert.deepEqual(await diagram(page),initial);
      }
      console.log(goal+' 확인: 세 내부 착수와 외부 착수의 생사, 복기 전후 판면');
      const side = Math.sqrt(initial.size);
      const coords = ([p]) => {
        const [r,c] = p.split(',').map(Number);
        return '['+String.fromCharCode(97+c,97+side-1-r)+']';
      };
      const setup = colour => [...initial].filter(([,v])=>v===colour).map(coords).join('');
      const sgf = '(;FF[4]GM[1]SZ['+side+']PL[B]AB'+setup('b')+'AW'+setup('w')+')';
      await page.goto(origin);
      await page.locator('input[type=file]').setInputFiles({name:'life.sgf',mimeType:'application/x-go-sgf',buffer:Buffer.from(sgf)});
      await page.getByRole('button',{name:'예시로 문제 만들기'}).click();
      await page.waitForURL('**/p/*');
      assert.match(await page.locator('h1').innerText(),new RegExp('사활 '+goal));
      console.log(goal+' 예시 SGF 재출제 확인');
    }
    assert.deepEqual(errors,[]);
  } finally { await browser.close(); }
}
run().catch(error=>{ console.error(error); process.exitCode=1; });
