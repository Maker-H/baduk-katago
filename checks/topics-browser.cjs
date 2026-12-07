const assert = require('node:assert/strict');
const { chromium } = require('playwright');

async function run() {
  const browser = await chromium.launch({channel:'chrome'});
  try {
    const page = await browser.newPage();
    const url = process.env.DOJO_URL || 'http://127.0.0.1:8765';
    await page.goto(url);
    const topics = await page.locator('[name=topic] option').allTextContents();
    for (const topic of topics.filter(t=>t!=='사활')) {
      await page.goto(url);
      await page.locator('select[name=topic]').selectOption(topic);
      if (topic==='축') await page.locator('select[name=depth]').selectOption('10');
      await page.getByRole('button',{name:'문제 만들기',exact:true}).click();
      await page.waitForURL('**/p/*');
      const puzzle = page.url();
      await page.getByRole('button',{name:/해답과/}).click();
      const answer = await page.locator('.stone.last').locator('..').getAttribute('value');
      const frames = JSON.parse(await page.locator('#frames').textContent());
      const black = frame => frame.stones.filter(([c])=>c==='b').length;
      const white = frame => frame.stones.filter(([c])=>c==='w').length;
      const end = frames.at(-1);
      if (['축','단수','장문','환격','양단수','패 만들기'].includes(topic))
        assert.ok(white(end) < white(frames[0]) + Math.floor((frames.length-1)/2));
      if (topic==='환격') {
        assert.equal(black(frames[1])-black(frames[2]),1);
        assert.deepEqual(frames[1].last,end.last);
        assert.ok(white(frames[2])-white(end)>1);
      }
      if (topic==='축') assert.equal(frames.length-1,11);
      await page.goto(puzzle);
      const outside = await page.locator('.vertex:enabled').evaluateAll(nodes => {
        const stones = nodes[0].parentElement.querySelectorAll('.vertex:disabled');
        const coords = [...stones].map(n=>n.value.split(',').map(Number));
        const distance = n => {
          const [r,c] = n.value.split(',').map(Number);
          return Math.min(...coords.map(([i,j])=>Math.abs(r-i)+Math.abs(c-j)));
        };
        return nodes.sort((a,b)=>distance(b)-distance(a))[0].value;
      });
      await page.locator('.vertex[value="'+outside+'"]').click();
      assert.equal(await page.locator('#replay h2').innerText(),'오답 수순');
      await page.goto(puzzle);
      await page.locator('.vertex[value="'+answer+'"]').click();
      assert.equal(await page.locator('#replay h2').innerText(),'풀이 재생');
      console.log(topic+' 생성, 오답 복기, 정답 채점');
    }
  } finally {await browser.close();}
}
run().catch(error=>{console.error(error);process.exitCode=1;});
