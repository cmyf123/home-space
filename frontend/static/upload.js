import {fillAlbumSelect, showAlbumForm} from './albums.js';

const $ = id => document.getElementById(id);
const allTypes = $('files').accept;
const videos = '.mp4,.webm,.m4v,.mov';
let context, tv, pending = [], sending = false, cancelled = false, xhr;
let manualNumbers = false;

const groups = () => context.files ? context.library.fileFolders : context.library.albums;

export function showUploader(options) {
  context = options;
  $('formats').open = false;
  document.querySelector('.upload-modes').hidden = context.files;
  $('uploadTitle').textContent = context.files ? '上传文件' : '上传到家庭空间';
  $('newUploadGroup').textContent = context.files ? '新建文件夹' : '新建相册';
  document.querySelector('label[for="uploadAlbum"]').textContent = context.files ? '目标文件夹' : '照片相册';
  fillAlbumSelect($('uploadAlbum'), groups(), context.albumId);
  const titles = new Set(context.library.items.filter(i => i.series).map(i => i.series));
  $('knownShows').replaceChildren(...Array.from(titles, title => new Option(title, title)));
  $('showName').value = context.series;
  $('season').value = context.season;
  suggestEpisode();
  setMode(context.tv);
  $('uploader').showModal();
}

function setMode(seriesMode) {
  tv = seriesMode;
  pending = [];
  $('normalMode').setAttribute('aria-pressed', !tv);
  $('tvMode').setAttribute('aria-pressed', tv);
  $('tvFields').hidden = !tv;
  $('albumFields').hidden = tv;
  $('queue').replaceChildren();
  $('uploadActions').hidden = true;
  $('files').accept = context.files ? '' : tv ? videos : allTypes;
  updateHint();
  $('limit').textContent = context.files ? '支持任意格式，单个文件不超过 ' + context.bytes(context.library.maxSize) + '。' : (tv ? '支持 ' : '支持 JPG、PNG、GIF、WebP、') +
    'MP4、MOV、M4V 和 WebM。视频推荐 H.264 + AAC，单个文件不超过 ' + context.bytes(context.library.maxSize) + '。';
}

function updateHint() {
  $('dropHint').textContent = context.files ? '支持任意格式，可多选或拖入，选择后自动上传' : tv ? '可多选，按文件名排序，确认集号后上传'
    : $('uploadAlbum').value ? '选择或拖入后自动上传，仅照片加入相册' : '或将文件拖到这里，选择后自动上传';
}
$('uploadAlbum').onchange = updateHint;
$('createUploadAlbum').onclick = () => showAlbumForm(null, album => {
  context.library = context.albumCreated(album);
  fillAlbumSelect($('uploadAlbum'), groups(), album.id);
  updateHint();
}, context.files ? 'file' : 'photo');

function nextNumber() {
  const series = $('showName').value.trim(), season = Number($('season').value);
  return context.library.items.reduce((next, item) =>
    item.series === series && item.season === season ? Math.max(next, item.episode + 1) : next, 1);
}
function renumber() {
  const start = Number($('firstEpisode').value);
  pending.forEach(({number}, i) => number.value = start + i);
}
function suggestEpisode() {
  manualNumbers = false;
  $('firstEpisode').value = nextNumber();
  renumber();
}
$('showName').onchange = $('season').onchange = () => {
  if (!manualNumbers) suggestEpisode();
};
$('firstEpisode').oninput = () => {
  manualNumbers = true;
  renumber();
};
$('normalMode').onclick = () => { if (tv) setMode(false); };
$('tvMode').onclick = () => { if (!tv) setMode(true); };

function choose(files) {
  if (!files.length || sending) return;
  const batch = Array.from(files);
  $('files').value = '';
  if (tv) {
    if (batch.some(file => !/\.(mp4|mov|m4v|webm)$/i.test(file.name))) {
      return context.toast('电视剧只能选择 MP4、MOV、M4V 或 WebM 视频');
    }
    batch.sort((a,b) => a.name.localeCompare(b.name, 'zh', {numeric:true}));
  }
  $('queue').replaceChildren();
  pending = batch.map(file => {
    const row = document.createElement('div');
    row.className = 'job';
    row.innerHTML = '<div class="job-name"><span class="filename"></span></div><progress value="0" max="1" hidden></progress><small>等待上传</small>';
    row.querySelector('.filename').textContent = file.name + ' · ' + context.bytes(file.size);
    row.title = file.name;
    let number;
    if (tv) {
      number = $('firstEpisode').cloneNode();
      number.removeAttribute('id');
      number.oninput = () => { manualNumbers = true; };
      number.setAttribute('aria-label', file.name + ' 集号');
      const label = document.createElement('label');
      label.append('第', number, '集');
      row.firstChild.prepend(label);
      row.lastChild.hidden = true;
    }
    $('queue').append(row);
    return {file, row, number};
  });
  $('uploadActions').hidden = false;
  $('startUpload').hidden = !tv;
  $('cancelUpload').hidden = $('done').hidden = true;
  if (tv) renumber();
  else upload();
}

function validEpisodes(series, season) {
  for (const input of $('tvFields').querySelectorAll('input')) {
    if (!input.reportValidity()) return false;
  }
  if (!series) { context.toast('请填写剧名'); return false; }
  const taken = new Set(context.library.items
    .filter(item => item.series === series && item.season === season).map(item => item.episode));
  for (const {number} of pending) {
    if (!number.reportValidity()) return false;
    const episode = number.valueAsNumber;
    if (taken.has(episode)) {
      number.focus();
      context.toast('第 ' + episode + ' 集已存在或重复，请修改集号');
      return false;
    }
    taken.add(episode);
  }
  return true;
}

function lockForm(locked) {
  for (const input of $('tvFields').querySelectorAll('input')) input.disabled = locked;
  $('uploadAlbum').disabled = $('createUploadAlbum').disabled = locked;
  $('tvMode').disabled = $('normalMode').disabled = $('drop').disabled = locked;
  $('cancelUpload').hidden = !locked;
  $('done').hidden = locked;
  $('startUpload').hidden = true;
}

// Stream files sequentially so low-power NAS devices process one cover at a time.
async function upload() {
  const series = tv ? $('showName').value.trim() : '';
  const season = Number($('season').value);
  const albumId = $('uploadAlbum').value || null;
  if (sending || !pending.length || (tv && !validEpisodes(series, season))) return;
  sending = true;
  cancelled = false;
  lockForm(true);
  const jobs = pending;
  pending = [];
  let success = 0, photoCount = 0;
  for (const {row, number} of jobs) {
    if (number) number.disabled = true;
    row.lastChild.hidden = false;
  }
  for (const {file, row, number} of jobs) {
    const status = row.lastChild, progress = row.querySelector('progress');
    if (cancelled) { status.textContent = '已取消'; continue; }
    progress.hidden = false;
    status.textContent = '正在上传…';
    try {
      const photo = /\.(jpe?g|png|gif|webp)$/i.test(file.name);
      const metadata = context.files ? (albumId ? {file_folder_id:albumId} : null) : tv ? {series, season, episode:number.value} : photo && albumId ? {album_id:albumId} : null;
      await send(file, progress, status, metadata);
      if (photo) photoCount++;
      progress.value = 1;
      status.textContent = '上传成功 · 已保存两份';
      success++;
    } catch (error) {
      status.textContent = error.message;
      row.classList.add('danger');
    } finally { xhr = null; }
  }
  context.library = await context.complete({success, series, season, photoCount, albumId});
  fillAlbumSelect($('uploadAlbum'), groups(), albumId);
  updateHint();
  if (tv) suggestEpisode();
  sending = false;
  lockForm(false);
}

$('startUpload').onclick = upload;
function send(file, progress, status, metadata) {
  return new Promise((resolve, reject) => {
    if (!context.files && !/\.(jpe?g|png|gif|webp|mp4|mov|m4v|webm)$/i.test(file.name)) return reject(new Error('不支持的文件格式'));
    if (file.size > context.library.maxSize || (!context.files && !file.size)) return reject(new Error('文件过大或为空'));
    xhr = new XMLHttpRequest();
    xhr.open('POST', (context.files ? '/api/files?name=' : '/api/media?name=') + encodeURIComponent(file.name) + (metadata ? '&' + new URLSearchParams(metadata) : ''));
    xhr.setRequestHeader('X-Home-Space','1');
    xhr.responseType = 'json';
    xhr.upload.onprogress = event => {
      progress.value = event.loaded / file.size;
      status.textContent = progress.value === 1 ? '正在完成双份保存…' : Math.floor(100 * progress.value) + '%';
    };
    xhr.onload = () => {
      if (xhr.status === 201) resolve();
      else reject(new Error(xhr.response?.error || '上传失败，请重试'));
    };
    xhr.onerror = () => reject(new Error('网络连接中断'));
    xhr.onabort = () => reject(new Error('已取消'));
    xhr.send(file);
  });
}
$('cancelUpload').onclick = () => { cancelled = true; xhr?.abort(); };
$('drop').onclick = () => $('files').click();
$('files').onchange = () => choose($('files').files);
$('drop').ondragover = event => { event.preventDefault(); $('drop').classList.add('over'); };
$('drop').ondragleave = () => $('drop').classList.remove('over');
$('drop').ondrop = event => {
  event.preventDefault();
  $('drop').classList.remove('over');
  choose(event.dataTransfer.files);
};
$('uploader').oncancel = event => {
  if (sending) { event.preventDefault(); context.toast('请等待上传完成或先取消上传'); }
};
document.querySelectorAll('.dismiss').forEach(btn => btn.onclick = () => {
  const dialog = btn.closest('dialog');
  if (sending && dialog === $('uploader')) return context.toast('请等待上传完成或先取消上传');
  dialog.close();
});
