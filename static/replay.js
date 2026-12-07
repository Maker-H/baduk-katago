const solution = JSON.parse(document.getElementById('frames').textContent);
const board = document.querySelector('.board-wrap');
const vertices = [...board.querySelectorAll('.vertex')];
const back = document.getElementById('back');
const next = document.getElementById('next');
const playback = document.getElementById('playback');
const analysis = document.getElementById('analysis');
const heading = document.querySelector('#replay h2');
const title = heading.textContent;
let frames = solution;
let index = 1;
let timer = null;

function render() {
  const frame = frames[index];
  const stones = new Map(frame.stones.map(([colour, point]) => [point.join(','), colour]));
  for (const vertex of vertices) {
    vertex.disabled = true;
    vertex.replaceChildren();
    const colour = stones.get(vertex.value);
    if (!colour) continue;
    const stone = document.createElement('span');
    stone.className = 'stone ' + colour;
    if (vertex.value === board.dataset.target) stone.textContent = '△';
    if (frame.last?.join(',') === vertex.value) stone.classList.add('last');
    vertex.append(stone);
  }
  playback.textContent = timer !== null ? '일시정지' : index === frames.length - 1 ? '처음부터 재생' : '계속 재생';
  document.getElementById('outcome').hidden = frames !== solution || index !== frames.length - 1;
  back.disabled = index === 0;
  next.disabled = index === frames.length - 1;
  document.querySelector('#replay output').textContent = frame.caption;
}
function pause() {
  clearInterval(timer);
  timer = null;
}

function start() {
  pause();
  if (index < frames.length - 1) {
    timer = setInterval(() => {
      index++;
      if (index === frames.length - 1) pause();
      render();
    }, 900);
  }
  render();
}

function step(amount) {
  pause();
  index += amount;
  render();
}

back.onclick = () => step(-1);
next.onclick = () => step(1);
playback.onclick = () => {
  if (timer !== null) {
    pause();
    render();
  } else {
    if (index === frames.length - 1) index = 0;
    start();
  }
};
if (analysis) {
  const variation = JSON.parse(document.getElementById('analysis-frames').textContent);
  analysis.onclick = () => {
    frames = frames === solution ? variation : solution;
    heading.textContent = frames === solution ? title : 'KataGo 전판 수순';
    analysis.textContent = frames === solution ? 'KataGo 전판 수순 재생' : '문제 풀이 재생';
    index = 0;
    start();
  };
}
window.addEventListener('pagehide', pause);
start();
