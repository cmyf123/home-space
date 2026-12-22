import {readDocument} from './reader.js';
import {icon} from './icons.js';
import {prepareDelete, api, date, bytes} from './common.js?v=65e3a09';
import {isVideo, matches, episodeLabel} from './library.js';

const $ = id => document.getElementById(id);
document.querySelectorAll('[data-icon]').forEach(el => el.outerHTML = icon(el.dataset.icon));
const pageSize = 12;
let library, page = 1, active, timer, expiry;
const typeOf = item => item.is_file ? 'file' : item.series ? 'tv' : isVideo(item) ? 'movie' : 'photo';
const labels = {file:'文件', photo:'照片', movie:'电影', tv:'电视剧'};
const endpoint = item => '/api/media/' + item.id;
const title = item => item.series ? [item.series, episodeLabel(item), item.title].join(' · ') : item.title;

function notice(text) {
  clearTimeout(timer);
  $('toast').textContent = text;
  $('toast').hidden = false;
  timer = setTimeout(() => $('toast').hidden = true, 3000);
}

function lock() {
  clearTimeout(expiry);
  document.querySelector('#reader')?.close();
  $('preview').close();
  $('edit').close();
  $('dashboard').hidden = $('logout').hidden = true;
  library = active = null;
  $('records').replaceChildren();
  $('query').value = '';
  $('password').value = '';
}

async function check() {
  lock();
  $('loginError').textContent = '';
  try {
    const state = await api('/api/admin/session');
    if (state.admin) return await load();
    $('setup').hidden = state.configured;
    $('login').hidden = !state.configured;
    $('gate').hidden = false;
    if (state.configured) $('password').focus();
  } catch (error) {
    $('gate').hidden = false;
    $('loginError').textContent = '无法连接管理服务，请刷新页面重试。';
  } finally {
    $('loading').hidden = true;
  }
}

function failed(error) {
  if (error.status === 403) {
    check();
    notice('管理会话已结束，请重新登录');
  } else {
    notice(error.message);
  }
}

$('retry').onclick = check;
$('login').onsubmit = async event => {
  event.preventDefault();
  const submit = event.submitter;
  submit.disabled = true;
  $('loginError').textContent = '';
  try {
    await api('/api/admin/login','POST',{password:$('password').value});
    await check();
  } catch (error) {
    $('loginError').textContent = error.message;
    $('password').select();
  } finally { submit.disabled = false; }
};
$('logout').onclick = async () => {
  try {
    await api('/api/admin/logout', 'POST');
    await check();
    notice('已退出管理');
  } catch (error) { notice('退出失败，请检查网络后重试'); }
};

function showDisk(id, disk) {
  $(id + 'Path').textContent = disk.path;
  $(id + 'Text').textContent = disk.writable
    ? '可用 ' + bytes(disk.free) + ' / 总计 ' + bytes(disk.total)
    : disk.free === 0 ? '空间不足' : '目录不可用或无写入权限';
  $(id + 'Text').classList.toggle('danger', !disk.writable);
  $(id).hidden = !disk.total;
  if (disk.total) {
    $(id).max = disk.total;
    $(id).value = disk.used;
  }
}

async function load() {
  library = await api('/api/admin/overview');
  const {items, disk, backupDisk} = library;
  const uploads = items.filter(item => !item.sample);
  showDisk('disk', disk);
  showDisk('backupDisk', backupDisk);
  const ready = disk.writable && backupDisk.writable;
  $('backupStatus').classList.toggle('danger', !ready);
  $('backupStatus').textContent = ready
    ? '新上传的原件和封面会保存两份。从网站删除时默认保留备份。相册和收藏等信息请另行备份数据库。'
    : '暂时无法双份保存。请检查两个目录的挂载、权限和剩余空间后再上传。';
  $('storage').textContent = '家庭原件 ' + uploads.length + ' 个 · ' +
    bytes(uploads.reduce((sum, item) => sum + item.size, 0)) + '，单文件上限 ' + bytes(library.maxSize);
  $('allowUploads').checked = library.allowUploads;
  $('showSamples').checked = library.showSamples;
  $('gate').hidden = true;
  $('dashboard').hidden = $('logout').hidden = false;
  clearTimeout(expiry);
  expiry = setTimeout(check, library.expiresIn * 1000);
  render();
}

for (const key of ['allowUploads','showSamples']) {
  $(key).onchange = async event => {
    const control = event.target;
    control.disabled = true;
    try {
      await api('/api/settings','PATCH',{[key]:control.checked});
      await load();
      notice('共享设置已保存');
    } catch (error) {
      control.checked = !control.checked;
      failed(error);
    } finally { control.disabled = false; }
  };
}

function row(item) {
  const node = document.createElement('div');
  node.className = 'file-row';
  const type = typeOf(item);
  node.innerHTML = `
    <button class="media-name"><img alt="" loading="lazy"><span><strong></strong><small></small></span></button>
    <span class="type type-${type}">${labels[type]}</span>
    <time>${date(item)}</time>
    <span class="file-size">${bytes(item.size)}</span>
    <div class="commands">
      <a title="下载原件" aria-label="下载原件">${icon('download')}</a>
      <button class="rename" title="重命名" aria-label="重命名">${icon('edit')}</button>
      <button class="remove" title="删除" aria-label="删除">${icon('trash')}</button>
    </div>`;
  if (item.is_file) node.querySelector('img').outerHTML = icon('file');
  else node.querySelector('img').src = endpoint(item) + '/cover';
  node.querySelector('strong').textContent = title(item);
  node.querySelector('small').textContent = item.sample ? '示例文件' : item.filename || item.ext;
  node.querySelector('.media-name').title = title(item);
  node.querySelector('.media-name').onclick = () => {
    if (item.readable) readDocument(item);
    else if (item.is_file) link.click();
    else preview(item);
  };
  const link = node.querySelector('a');
  link.href = endpoint(item) + '/file';
  link.download = item.title + item.ext;
  node.querySelector('.rename').onclick = () => manage(item, false);
  node.querySelector('.remove').onclick = () => manage(item, true);
  return node;
}

function render() {
  if (!library) return;
  const type = $('type').value;
  const query = $('query').value.trim();
  const files = library.items.filter(item => (type === 'all' || typeOf(item) === type) &&
    (!query || matches(item, query)));
  const sort = $('orderBy').value;
  if (sort === 'large') files.sort((a,b) => b.size - a.size);
  if (sort === 'old') files.reverse();
  if (sort === 'name') files.sort((a,b) => title(a).localeCompare(title(b),'zh',{numeric:true}));
  const total = Math.max(1, Math.ceil(files.length / pageSize));
  page = Math.min(page, total);
  $('count').textContent = files.length;
  $('records').replaceChildren(...files.slice((page - 1) * pageSize, page * pageSize).map(row));
  $('noFiles').hidden = !!files.length;
  $('noFiles').textContent = query || type !== 'all' ? '没有匹配的文件' : '还没有文件，回到首页即可上传';
  $('pages').hidden = total === 1;
  $('previous').disabled = page === 1;
  $('following').disabled = page === total;
  $('page').textContent = page + ' / ' + total;
}
$('previous').onclick = () => { page--; render(); };
$('following').onclick = () => { page++; render(); };
$('query').oninput = $('type').onchange = $('orderBy').onchange = () => { page = 1; render(); };

function preview(item) {
  $('previewTitle').textContent = title(item);
  const media = document.createElement(isVideo(item) ? 'video' : 'img');
  if (isVideo(item)) media.controls = media.playsInline = true;
  else media.alt = item.title;
  media.src = endpoint(item) + '/file';
  $('player').replaceChildren(media);
  $('preview').showModal();
}
$('close').onclick = () => $('preview').close();
$('preview').onclose = () => {
  $('player').querySelector('video')?.pause();
  $('player').replaceChildren();
};

function manage(item, removing) {
  active = item;
  $('editError').textContent = '';
  $('actionTitle').textContent = removing ? '删除文件' : '重命名';
  $('apply').textContent = removing ? '确认删除' : '保存';
  $('apply').classList.toggle('red', removing);
  $('prompt').hidden = !removing;
  prepareDelete(removing, active, title(item), $('prompt'), $('apply'), true);
  $('title').hidden = $('title').disabled = removing;
  $('title').maxLength = item.is_file ? 255 : 150;
  $('title').value = item.title;
  $('edit').showModal();
  if (!removing) $('title').select();
}
$('cancel').onclick = () => $('edit').close();
$('change').onsubmit = async event => {
  event.preventDefault();
  const deleting = $('title').disabled;
  $('apply').disabled = true;
  try {
    if (deleting) await api(endpoint(active) + ($('deleteBackup').checked ? '?deleteBackup=true' : ''), 'DELETE');
    else await api(endpoint(active), 'PATCH', {title:$('title').value});
    $('edit').close();
    await load();
    notice(deleting ? '已删除文件' : '名称已更新');
  } catch (error) {
    if (error.status === 403 || !$('edit').open) failed(error);
    else $('editError').textContent = error.message;
  } finally { $('apply').disabled = false; }
};

window.addEventListener('pagehide', lock);
window.addEventListener('pageshow', event => { if (event.persisted) check(); });
check();
