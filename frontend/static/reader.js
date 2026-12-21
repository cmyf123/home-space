import {icon} from './icons.js';

export async function readDocument(item) {
  const dialog = document.createElement('dialog');
  dialog.id = 'reader';
  dialog.setAttribute('aria-labelledby', 'readerTitle');
  dialog.innerHTML = `
    <div class="reader-bar">
      <button aria-label="关闭阅读" autofocus>${icon('close')}</button>
      <strong id="readerTitle"></strong>
      <a>${icon('download')}下载原件</a>
    </div>
    <div class="reader-body" tabindex="0">
      <p role="status">正在打开文档…</p>
    </div>
    <div class="reader-tools">
      <div class="reader-pages" hidden>
        <button aria-label="上一页">${icon('prev')}</button>
        <span aria-live="polite"></span>
        <button aria-label="下一页">${icon('next')}</button>
      </div>
      <button aria-label="缩小">A−</button>
      <button aria-label="放大">A＋</button>
    </div>`;
  const body = dialog.querySelector('.reader-body');
  const status = body.querySelector('p');
  const link = dialog.querySelector('a');
  const pages = dialog.querySelector('.reader-pages');
  const [close, prev, next, minus, plus] = dialog.querySelectorAll('button');
  const url = '/api/media/' + item.id + '/read';
  const controller = new AbortController();
  let current = 1, total = 0, size = 0, paper;

  dialog.querySelector('strong').textContent = item.title;
  link.href = '/api/media/' + item.id + '/file';
  link.download = item.title;
  close.onclick = () => dialog.close();
  dialog.onclose = () => {
    controller.abort();
    dialog.remove();
  };
  document.body.append(dialog);
  dialog.showModal();

  function zoom(step) {
    size = Math.max(-2, Math.min(6, size + step));
    minus.disabled = size === -2;
    plus.disabled = size === 6;
    if (total) paper.style.width = (100 + size * 25) + '%';
    else paper.style.fontSize = (18 + size * 2) + 'px';
  }
  function showPage(page) {
    if (page < 1 || page > total) return;
    current = page;
    prev.disabled = current === 1;
    next.disabled = current === total;
    pages.querySelector('span').textContent = current + ' / ' + total;
    status.hidden = false;
    status.textContent = '正在加载第 ' + current + ' 页…';
    paper?.remove();
    paper = new Image();
    const image = paper;
    image.alt = '第 ' + current + ' 页';
    image.hidden = true;
    image.onload = () => {
      if (paper !== image) return;
      status.hidden = true;
      image.hidden = false;
      body.scrollTo(0, 0);
    };
    image.onerror = () => {
      if (paper === image) status.textContent = '此页加载失败，请重新打开或下载原件。';
    };
    zoom(0);
    body.append(image);
    image.src = url + '?page=' + page;
  }
  minus.disabled = plus.disabled = true;
  try {
    const response = await fetch(url, {signal:controller.signal});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || '暂时无法阅读此文档');
    minus.disabled = plus.disabled = false;
    minus.onclick = () => zoom(-1);
    plus.onclick = () => zoom(1);
    if (data.pages) {
      total = data.pages;
      pages.hidden = false;
      prev.onclick = () => showPage(current - 1);
      next.onclick = () => showPage(current + 1);
      dialog.onkeydown = event => {
        if (event.key === 'ArrowLeft') showPage(current - 1);
        if (event.key === 'ArrowRight') showPage(current + 1);
      };
      showPage(1);
    } else {
      paper = document.createElement('pre');
      paper.textContent = data.text?.trim() ? data.text : '没有可显示的文字，可下载原件查看。';
      body.replaceChildren(paper);
      zoom(0);
    }
  } catch (e) {
    if (!controller.signal.aborted) {
      status.textContent = (e.name === 'Error' ? e.message : '文档加载失败') + '，请下载原件查看。';
    }
  }
}
