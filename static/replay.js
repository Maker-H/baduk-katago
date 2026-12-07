const frames = JSON.parse(document.getElementById('frames').textContent);
const board = document.querySelector('.board-wrap');
const vertices = [...board.querySelectorAll('.vertex')];
const back = document.getElementById('back');
const next = document.getElementById('next');
let index = 1;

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
  back.disabled = index === 0;
  next.disabled = index === frames.length - 1;
  document.querySelector('#replay output').textContent = frame.caption;
}
back.onclick = () => { index--; render(); };
next.onclick = () => { index++; render(); };
render();
