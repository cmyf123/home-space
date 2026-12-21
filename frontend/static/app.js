import {readDocument} from './reader.js';
import {prepareDelete, date, bytes, api} from './common.js';
import {showUploader} from './upload.js';
import {icon} from './icons.js';
import {isVideo, episodeOrder, episodeLabel, selectItems} from './library.js';
import {fillAlbumSelect, renderCollections, showAlbumForm} from './albums.js';

const $ = id => document.getElementById(id);
document.querySelectorAll('[data-icon]').forEach(el => el.outerHTML = icon(el.dataset.icon));
function updateDate() {
  const now = new Date();
  $('today').textContent = now.toLocaleDateString('zh-CN', {month:'long', day:'numeric', weekday:'long'}).replace('星期', '  星期');
  $('today').dateTime = now.toLocaleDateString('sv-SE');
}
updateDate();
const category = {home: '最近添加', photo: '全部照片', file: '全部文件', movie: '全部电影', tv: '全部电视剧', heart: '我的收藏'};
const pageSize = 40;
let library, shown = [], tab = 'home', limit = pageSize;
let active, viewing, slide, toastTimer;
const fileURL = item => '/api/media/' + item.id + '/file';
const endpoint = item => '/api/media/' + item.id;
let selectedSeries = '', selectedSeason = 1;
let selectedCollection;
const searchTips = {home:'搜索照片、电影、剧集', movie:'搜索电影名或文件名', tv:'搜索剧名、集名或集号',
                    photo:'搜索照片', file:'搜索文件名', heart:'搜索收藏'};
function duration(seconds) {
  const t = Math.max(1, Math.round(seconds));
  const two = n => String(n).padStart(2, '0');
  return (t >= 3600 ? Math.floor(t / 3600) + ':' : '') + two(Math.floor(t / 60) % 60) + ':' + two(t % 60);
}
function toast(text) {
  clearTimeout(toastTimer);
  const target = $('manage').open ? $('manage') : document.querySelector('dialog[open]') || document.body;
  target.append($('toast'));
  $('toast').textContent = text;
  $('toast').hidden = false;
  toastTimer = setTimeout(() => $('toast').hidden = true, 2500);
}
async function refresh() {
  try {
    library = await api('/api/media');
    render();
  } catch (error) {
    if (library) toast('同步失败，请稍后刷新');
    else empty('无法连接到媒体服务', '重试', refresh);
  }
}

function card(item) {
  const node = document.createElement('article');
  node.className = 'card';
  node.innerHTML = `
    <button class="open">
      <span class="thumb">
        ${item.is_file ? '<span class="document">' + icon('file') + '<b></b></span>' : '<img loading="lazy" alt="" src="' + endpoint(item) + '/cover">'}
        ${isVideo(item) ? '<span class="play">' + icon('play') + '</span><span class="length">' + duration(item.duration) + '</span>' : ''}
      </span>
      <span class="meta"><span class="title"></span><span class="date">${date(item)}</span>
      <span class="size">${bytes(item.size)}</span></span>
    </button>
    <button class="like" aria-label="收藏" aria-pressed="${!!item.favorite}">${icon('heart')}</button>
    <button class="more" aria-label="更多操作">${icon('more')}</button>`;
  node.querySelector('.title').textContent = item.title;
  if (item.is_file) {
    node.classList.add('file-card');
    const ext = item.title.match(/\.([a-z0-9]{1,8})$/i)?.[1]?.toUpperCase() || 'FILE';
    node.querySelector('.document b').textContent = ext;
    node.dataset.tone = /^(PDF|PPTX?)$/.test(ext) ? 'coral' : /^(XLSX?|CSV|ODS)$/.test(ext) ? 'sage'
      : /^(ZIP|RAR|TAR|GZ|7Z)$/.test(ext) ? 'gold' : 'blue';
    const open = node.querySelector('.open');
    if (item.readable) {
      open.title = '阅读 ' + item.title;
      open.onclick = () => readDocument(item);
      node.querySelector('.thumb').insertAdjacentHTML('beforeend', '<span class="read-label">阅读</span>');
    } else {
      const link = document.createElement('a');
      link.className = 'open';
      link.title = '下载 ' + item.title;
      download(link, item);
      link.append(...open.childNodes);
      open.replaceWith(link);
      node.querySelector('.thumb').insertAdjacentHTML('beforeend', icon('download'));
    }
    node.querySelector('.date').textContent = bytes(item.size) + ' · ' + date(item);
  }
  if (item.seasons) {
    node.classList.add('show-card');
    node.querySelector('.like').remove();
    node.querySelector('.more').remove();
    node.querySelector('.thumb').insertAdjacentHTML('beforeend',
      '<span class="length">' + icon('tv') + item.seasons.size + ' 季 · ' + item.count + ' 集</span>');
    node.querySelector('.date').textContent = '更新于 ' + date(item);
    node.querySelector('.open').onclick = () => changeTab('tv', {series:item.title});
    return node;
  }
  if (item.series) {
    node.querySelector('.title').textContent = selectedSeries ? '第 ' + item.episode + ' 集 · ' + item.title : item.series;
    node.querySelector('.date').textContent = selectedSeries ? date(item) : episodeLabel(item) + ' · ' + item.title;
  }
  if (!item.is_file) node.querySelector('.open').onclick = () => {
    viewing = tab === 'heart' ? shown.filter(other => !other.is_file) : item.series
      ? library.items.filter(other => other.series === item.series).sort(episodeOrder)
      : shown.filter(other => !other.is_file && !other.seasons && !other.series);
    openSlide(viewing.indexOf(item));
    $('viewer').showModal();
  };
  node.querySelector('.like').onclick = () => favorite(item);
  node.querySelector('.more').onclick = event => showMenu(item, event.currentTarget);
  return node;
}
function empty(text, label, action) {
  const box = $('empty');
  box.hidden = false;
  box.innerHTML = icon(tab === 'home' ? 'photo' : tab) + '<p></p><button></button>';
  box.querySelector('p').textContent = text;
  box.querySelector('button').textContent = label;
  box.querySelector('button').onclick = action;
}
function render() {
  if (!library) return;
  const { items, albums, admin, allowUploads } = library;
  $('viewerDelete').hidden = !admin;
  $('deleteLogin').hidden = admin;
  $('rename').hidden = $('remove').hidden = $('sampleSetting').hidden = !admin;
  $('upload').hidden = $('addEpisodes').hidden = !(admin || allowUploads);
  $('adminLink').textContent = admin ? '管理后台 · 已登录' : '管理后台';
  $('uploadNotice').hidden = admin || allowUploads;
  $('fileCount').textContent = items.filter(item => item.is_file).length;
  $('photos').textContent = items.filter(item => !item.is_file && !isVideo(item)).length;
  $('movies').textContent = items.filter(item => isVideo(item) && !item.series).length;
  $('shows').textContent = new Set(items.filter(item => item.series).map(item => item.series)).size;

  const query = $('search').value.trim();
  const favorites = tab === 'heart';
  const files = tab === 'file';
  const groups = files ? library.fileFolders : favorites ? library.favoriteFolders : albums;
  const group = groups.find(a => a.id === selectedCollection);
  if (!groups.length || (selectedCollection && !group)) selectedCollection = undefined;
  $('albumBar').hidden = !favorites && ((!files && tab !== 'photo') || !(groups.length || admin || allowUploads));
  $('newAlbum').hidden = !(favorites || admin || allowUploads);
  $('editAlbum').hidden = !admin || !group || !!query;
  if (!$('albumBar').hidden) renderCollections(groups, items, selectedCollection, selectCollection, tab);
  const tip = selectedSeries ? '搜索本季剧集' : group ? (files ? '搜索文件夹内的文件' : favorites ? '搜索文件夹内的收藏' : '搜索相册内的照片') : searchTips[tab];
  $('search').placeholder = tip;
  $('search').setAttribute('aria-label', tip);

  if (selectedSeries) {
    const seasons = [...new Set(items.filter(item => item.series === selectedSeries)
      .map(item => item.season))].sort((a,b) => a-b);
    if (!seasons.length) return changeTab('tv');
    if (!seasons.includes(selectedSeason)) selectedSeason = seasons[0];
    $('seasonPicker').replaceChildren(...seasons.map(n => new Option('第 ' + n + ' 季', n)));
    $('seasonPicker').value = selectedSeason;
    $('seriesName').textContent = selectedSeries;
  }
  $('sortControl').hidden = !!selectedSeries;
  $('seriesBar').hidden = $('seasonPicker').hidden = !selectedSeries;
  const welcome = tab === 'home' && !query;
  document.querySelector('.hero').hidden = $('sprig').hidden = !welcome;
  shown = selectItems(items, {tab, series:selectedSeries, season:selectedSeason,
    query, sort:$('sort').value, collectionId:selectedCollection});
  const count = shown.length;
  const groupHeading = selectedCollection === null ? '未分类' : group?.name;
  $('heading').textContent = query ? (tab === 'movie' ? count + ' 部电影' : '搜索结果 · ' + count)
    : selectedSeries ? '共 ' + count + ' 集' : groupHeading || category[tab];
  $('total').hidden = !!(welcome || selectedSeries || query);
  $('total').textContent = count;
  if (query) {
    const clear = document.createElement('button');
    clear.innerHTML = icon('close');
    clear.setAttribute('aria-label','清除搜索');
    clear.onclick = clearSearch;
    $('heading').append(clear);
  }
  $('load').hidden = shown.length <= limit;
  $('gallery').replaceChildren(...shown.slice(0, limit).map(card));
  $('empty').hidden = true;
  $('empty').classList.toggle('no-results', !!query);
  if (!shown.length) {
    if (query) empty(tab === 'movie' ? '未找到匹配的电影' : '当前分类没有匹配的内容', '清除搜索', clearSearch);
    else if (favorites && selectedCollection !== undefined) {
      empty(group ? '在收藏的「⋯」菜单中选择「移至收藏文件夹」' : '没有未分类的收藏', '查看全部收藏', () => selectCollection());
    }
    else if (favorites) empty('点击爱心，收藏喜欢的照片和视频', '返回首页', () => changeTab('home'));
    else if (!admin && !allowUploads) empty('这里还没有内容，家庭上传已暂停', '刷新', refresh);
    else if (files) empty('这里还没有文件，支持上传任意格式', '上传文件', openUpload);
    else if (tab === 'photo') empty(group ? '给这个相册添上第一张照片吧' : '这里还没有照片', '上传照片', openUpload);
    else if (tab === 'tv') empty('还没有电视剧，上传后可按季选集播放', '上传电视剧', openUpload);
    else empty('这里还空着，放一张喜欢的照片吧', '上传照片或电影', openUpload);
  }
}
function clearSearch() {
  $('search').value = '';
  limit = pageSize;
  render();
}
function selectCollection(id) {
  selectedCollection = id;
  clearSearch();
}
function editCollection(existing) {
  const favorites = tab === 'heart';
  const groups = tab === 'file' ? library.fileFolders : favorites ? library.favoriteFolders : library.albums;
  const current = existing ? groups.find(a => a.id === selectedCollection) : null;
  showAlbumForm(current, async saved => {
    await refresh();
    selectCollection(saved?.id);
    if (current) toast(saved ? '名称已保存' : tab === 'file' ? '文件夹已删除，文件已保留' : favorites ? '文件夹已删除，收藏已保留' : '相册已删除，照片已保留');
  }, tab);
}
$('newAlbum').onclick = () => editCollection(false);
$('editAlbum').onclick = () => editCollection(true);
$('seasonPicker').onchange = () => {
  selectedSeason = Number($('seasonPicker').value);
  clearSearch();
};
function changeTab(name, {series = '', season = 1, albumId} = {}) {
  tab = name;
  selectedSeries = series;
  selectedSeason = season;
  selectedCollection = albumId;
  document.querySelector('.bar').classList.toggle('scoped', tab !== 'home');
  limit = pageSize;
  $('search').value = '';
  document.querySelectorAll('nav button').forEach(el => {
    if (el.dataset.tab === tab) el.setAttribute('aria-current','page');
    else el.removeAttribute('aria-current');
  });
  render();
  window.scrollTo(0, 0);
}
document.querySelectorAll('[data-tab]').forEach(el => el.onclick = () => {
  if ($('settings').open) $('settings').close();
  changeTab(el.dataset.tab);
});
$('search').oninput = () => { limit = pageSize; render(); };
$('sort').onchange = event => {
  $('order').textContent = event.target.selectedOptions[0].textContent;
  render();
};
$('load').onclick = () => { limit += pageSize; render(); };
for (const view of ['grid', 'list']) {
  $(view).onclick = () => {
    $('gallery').classList.toggle('rows', view === 'list');
    $('grid').setAttribute('aria-pressed', view === 'grid');
    $('list').setAttribute('aria-pressed', view === 'list');
  };
}

// Media viewer
async function favorite(item) {
  try {
    Object.assign(item, await api(endpoint(item),'PATCH',{favorite:!item.favorite}));
    library.favoriteFolders = [...library.favoriteFolders];
    $('like').setAttribute('aria-pressed', !!viewing?.[slide]?.favorite);
    render();
  } catch (error) { toast(error.message); }
}
function download(link, item) {
  link.href = fileURL(item);
  link.download = item.title + item.ext;
}
function stopSlide() {
  const player = $('screen').querySelector('video');
  if (player) {
    player.pause();
    player.removeAttribute('src');
    player.load();
  }
  $('screen').replaceChildren();
  $('viewer').style.removeProperty('--backdrop');
  $('viewer').classList.remove('photo-view');
}
function openSlide(index) {
  stopSlide();
  slide = (index + viewing.length) % viewing.length;
  const item = viewing[slide];
  const media = document.createElement(isVideo(item) ? 'video' : 'img');
  if (isVideo(item)) {
    media.controls = media.autoplay = media.playsInline = true;
    media.poster = endpoint(item) + '/cover';
    if (item.series && tab !== 'heart') media.onended = () => {
      if (media.isConnected && slide + 1 < viewing.length) openSlide(slide + 1);
    };
  } else {
    media.alt = item.title;
    $('viewer').style.setProperty('--backdrop', 'url(' + endpoint(item) + '/cover)');
    $('viewer').classList.add('photo-view');
    media.classList.toggle('sample', !!item.sample);
  }
  media.onerror = () => {
    if (media.isConnected) $('screen').textContent = '浏览器无法打开此文件，请下载原件查看。';
  };
  media.src = fileURL(item);
  $('screen').append(media);
  $('prev').hidden = $('next').hidden = viewing.length < 2;
  $('position').textContent = (slide + 1) + ' / ' + viewing.length;
  $('caption').textContent = item.series
    ? [item.series, episodeLabel(item), item.title].join(' · ') : item.title;
  $('detail').textContent = [date(item), bytes(item.size), item.ext.slice(1).toUpperCase(),
    item.sample ? '示例' : '', library.albums.find(album => album.id === item.album_id)?.name].filter(Boolean).join(' · ');
  $('like').setAttribute('aria-pressed', !!item.favorite);
  download($('download'), item);
}
$('viewer').onclose = () => { stopSlide(); viewing = null; };
$('like').onclick = () => favorite(viewing[slide]);
$('prev').onclick = () => openSlide(slide - 1);
$('next').onclick = () => openSlide(slide + 1);
let touchStart;
$('screen').ontouchstart = event => {
  touchStart = event.touches.length === 1 && event.target.tagName === 'IMG' ? event.touches[0] : null;
};
$('screen').ontouchend = event => {
  if (!touchStart || viewing.length < 2 || window.visualViewport?.scale > 1) return;
  const end = event.changedTouches[0];
  const dx = end.clientX - touchStart.clientX;
  const dy = end.clientY - touchStart.clientY;
  touchStart = null;
  if (Math.abs(dx) > Math.max(50, Math.abs(dy) * 2)) openSlide(slide + (dx < 0 ? 1 : -1));
};
$('viewer').onkeydown = event => {
  if (event.target.tagName === 'VIDEO' || viewing.length < 2) return;
  if (event.key === 'ArrowLeft') openSlide(slide - 1);
  if (event.key === 'ArrowRight') openSlide(slide + 1);
};

// Item actions
const menu = $('menu');
function showMenu(item, button) {
  active = item;
  $('moveFavorite').hidden = !library.favoriteFolders.length;
  $('moveFavorite').lastChild.textContent = item.favorite ? '移至收藏文件夹' : '收藏到文件夹';
  $('moveFile').hidden = !library.admin || !item.is_file || !library.fileFolders.length;
  $('movePhoto').hidden = item.is_file || !library.admin || item.sample || isVideo(item) || !library.albums.length;
  download($('save'), item);
  const rect = button.getBoundingClientRect();
  menu.showPopover();
  menu.style.left = Math.max(8, rect.right - menu.offsetWidth) + 'px';
  menu.style.top = (rect.bottom + menu.offsetHeight < innerHeight
    ? rect.bottom : rect.top - menu.offsetHeight) + 'px';
}
window.addEventListener('scroll', () => menu.hidePopover(), {passive:true});
$('save').onclick = () => menu.hidePopover();
$('viewerDelete').onclick = () => {
  active = viewing[slide];
  $('screen').querySelector('video')?.pause();
  manage('remove');
};
function manage(action) {
  menu.hidePopover();
  const folder = action === 'moveFavorite', file = action === 'moveFile';
  const removing = action === 'remove', moving = action === 'movePhoto' || folder || file;
  $('moveTo').name = file ? 'file_folder_id' : folder ? 'folder_id' : 'album_id';
  $('moveTo').setAttribute('aria-label', file ? '目标文件夹' : folder ? '目标收藏文件夹' : '目标相册');
  $('manageTitle').textContent = file ? '移动文件' : folder ? '选择收藏文件夹' : moving ? '更改相册' : removing ? '删除文件' : '重命名';
  $('confirm').textContent = removing ? '确认删除' : '保存';
  $('confirm').classList.toggle('red', removing);
  $('newName').hidden = $('newName').disabled = removing || moving;
  $('moveTo').hidden = !moving;
  if (moving) fillAlbumSelect($('moveTo'), file ? library.fileFolders : folder ? library.favoriteFolders : library.albums, active[$('moveTo').name]);
  $('warning').hidden = !removing;
  prepareDelete(removing, active, active.series ? [active.series, episodeLabel(active), active.title].join(' · ') : active.title, $('warning'), $('confirm'));
  $('newName').maxLength = active.is_file ? 255 : 150;
  $('newName').value = active.title;
  $('manage').showModal();
  if (!removing && !moving) $('newName').select();
}
for (const action of ['rename', 'remove', 'movePhoto', 'moveFavorite', 'moveFile']) $(action).onclick = () => manage(action);
$('editForm').onsubmit = async event => {
  event.preventDefault();
  const removing = !$('warning').hidden, moving = !$('moveTo').hidden;
  const folder = moving && $('moveTo').name === 'folder_id';
  $('confirm').disabled = true;
  try {
    if (removing) await api(endpoint(active) + ($('deleteBackup').checked ? '?deleteBackup=true' : ''), 'DELETE');
    else if (folder) await api(endpoint(active), 'PATCH', {favorite:true, folder_id:$('moveTo').value || null});
    else if (moving) await api(endpoint(active), 'PATCH', {[$('moveTo').name]:$('moveTo').value || null});
    else await api(endpoint(active), 'PATCH', {title:$('newName').value});
    $('manage').close();
    if (removing && $('viewer').open) $('viewer').close();
    await refresh();
    toast(removing ? '文件已删除' : folder ? '收藏已更新' : moving ? '已移动' : '名称已保存');
  } catch (error) { toast(error.message); }
  finally { $('confirm').disabled = false; }
};
$('profile').onclick = () => {
  if (!library) return refresh();
  const uploads = library.items.filter(item => !item.sample);
  $('usage').textContent = '已上传 ' + uploads.length + ' 个文件 · ' + bytes(uploads.reduce((sum,i) => sum+i.size, 0));
  $('samples').checked = library.showSamples;
  $('androidApp').hidden = !/Android/i.test(navigator.userAgent) || navigator.userAgent.includes('HomeSpaceAndroid/');
  $('settings').showModal();
};
$('samples').onchange = async () => {
  $('samples').disabled = true;
  try {
    await api('/api/settings','PATCH',{showSamples:$('samples').checked});
    await refresh();
  } catch (error) {
    $('samples').checked = library.showSamples;
    toast(error.message);
  } finally { $('samples').disabled = false; }
};

function openUpload() {
  if (!library) return refresh();
  if (!library.admin && !library.allowUploads) return toast('家庭上传已暂停');
  showUploader({
    library, files:tab === 'file', tv:tab === 'tv', series:selectedSeries, season:selectedSeason, albumId:['photo','file'].includes(tab) ? selectedCollection : undefined, bytes, toast,
    albumCreated(album) {
      const key = tab === 'file' ? 'fileFolders' : 'albums';
      library[key] = [album, ...library[key]];
      render();
      return library;
    },
    async complete({success, series, season, photoCount, albumId}) {
      await refresh();
      if (!success) return library;
      $('sort').value = 'new';
      $('order').textContent = '最新上传';
      if (tab === 'file') changeTab('file', {albumId});
      else if (photoCount && (albumId || tab === 'photo')) changeTab('photo', {albumId});
      else changeTab(series ? 'tv' : 'home', {series, season});
      return library;
    },
  });
}
$('upload').onclick = $('addEpisodes').onclick = openUpload;
window.addEventListener('pageshow', event => { if (event.persisted) refresh(); });
window.addEventListener('focus', () => {
  updateDate();
  if (!document.querySelector('dialog[open]') && !menu.matches(':popover-open')) refresh();
});
refresh();
