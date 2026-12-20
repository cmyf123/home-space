import {api} from './common.js';
import {icon} from './icons.js';
import {isVideo} from './library.js';

const $ = id => document.getElementById(id);

export function fillAlbumSelect(select, albums, albumId) {
  select.replaceChildren(new Option('未分类', ''), ...albums.map(album => new Option(album.name, album.id)));
  select.value = albums.some(album => album.id === albumId) ? albumId : '';
}

function collectionButtons(groupsList, items, select, tab) {
  const favorites = tab === 'heart', files = tab === 'file';
  const all = {name:files ? '全部文件' : favorites ? '全部收藏' : '全部照片', count:0};
  const groups = new Map(groupsList.map(album => [album.id, {...album, count:0}]));
  groups.set(null, {id:null, name:'未分类', count:0});
  for (const item of items) {
    if (files ? !item.is_file : favorites ? !item.favorite : item.is_file || isVideo(item)) continue;
    all.count++;
    const group = groups.get(files ? item.file_folder_id : favorites ? item.folder_id : item.album_id);
    if (!group) continue;
    group.count++;
    // The first photo is the latest upload, independent of the current sort or search.
    if (!item.is_file && !group.cover && group.id) group.cover = item.id;
  }
  return [all, ...groups.values()].map(group => {
    const button = document.createElement('button');
    button.className = 'album';
    button.value = group.id ?? (group === all ? 'all' : '');
    button.title = group.name;
    button.innerHTML = '<span class="album-art"></span><span><strong></strong><small></small></span>';
    const art = button.firstChild;
    if (group.cover) {
      const img = document.createElement('img');
      img.loading = 'lazy';
      img.alt = '';
      img.src = '/api/media/' + group.cover + '/cover';
      art.append(img);
    } else {
      art.innerHTML = icon(group === all ? 'grid' : files || favorites ? 'folder' : group.id ? 'album' : 'photo');
    }
    button.querySelector('strong').textContent = group.name;
    button.querySelector('small').textContent = group.count + (files ? ' 个' : favorites ? ' 项' : ' 张');
    button.onclick = () => select(group.id);
    return button;
  });
}

// Rebuild the cards only when the library or favorite membership changes.
let renderedGroups;
export function renderCollections(groups, items, selected, select, tab) {
  const favorites = tab === 'heart', files = tab === 'file';
  const list = $('albumList');
  const label = files ? '文件夹' : favorites ? '收藏文件夹' : '相册';
  $('collectionTitle').textContent = files ? '家庭文件' : favorites ? label : '家庭相册';
  $('newCollectionLabel').textContent = files || favorites ? '新建文件夹' : '新建相册';
  $('editAlbum').title = '管理' + label;
  $('editAlbum').setAttribute('aria-label', '管理' + label);
  list.setAttribute('aria-label', files ? '按文件夹查看文件' : favorites ? '按文件夹查看收藏' : '按相册查看照片');
  list.hidden = !groups.length;
  if (list.hidden) return;
  if (renderedGroups !== groups) {
    list.replaceChildren(...collectionButtons(groups, items, select, tab));
    renderedGroups = groups;
  }
  // An undefined filter shows all photos. Null matches photos without an album.
  const value = selected === undefined ? 'all' : selected || '';
  for (const button of list.children) {
    const active = button.value === value;
    if (active && button.getAttribute('aria-pressed') !== 'true') {
      list.scrollLeft = button.offsetLeft - list.offsetLeft - (list.clientWidth - button.offsetWidth) / 2;
    }
    button.setAttribute('aria-pressed', active);
  }
}

export function showAlbumForm(album, onSaved, tab = 'photo') {
  const favorites = tab === 'heart', files = tab === 'file';
  const label = files ? '文件夹' : favorites ? '收藏文件夹' : '相册';
  const base = files ? '/api/file-folders' : favorites ? '/api/favorite-folders' : '/api/albums';
  const dialog = $('albumDialog'), input = $('albumName'), save = $('saveAlbum');
  let deleting = false;
  $('albumTitle').textContent = (album ? '管理' : '新建') + label;
  input.setAttribute('aria-label', label + '名称');
  input.placeholder = files ? '文件夹名称，如「家庭资料」' : favorites ? '文件夹名称，如「周末想看」' : '相册名称，如「夏天的旅行」';
  $('deleteAlbum').textContent = '删除' + label;
  input.value = album?.name || '';
  input.hidden = input.disabled = false;
  $('albumHint').textContent = label + '对全家可见，名称最多 60 个字符。';
  $('albumError').textContent = '';
  $('deleteAlbum').hidden = !album;
  save.textContent = album ? '保存' : '创建';
  save.classList.remove('red');
  $('deleteAlbum').onclick = () => {
    deleting = true;
    input.hidden = input.disabled = $('deleteAlbum').hidden = true;
    $('albumTitle').textContent = '删除' + label;
    $('albumHint').textContent = '确定删除「' + album.name + '」吗？' +
      (files ? '文件会移到“未分类”，原件和备份都会保留。' : favorites ? '其中的收藏将移到“未分类”，原文件不受影响。' : '照片会保留在“未分类”中，全家仍可查看。');
    $('albumError').textContent = '';
    save.textContent = '确认删除';
    save.classList.add('red');
  };
  $('albumForm').onsubmit = async event => {
    event.preventDefault();
    if (save.disabled) return;
    save.disabled = $('deleteAlbum').disabled = true;
    try {
      const path = album ? base + '/' + album.id : base;
      const result = await api(path, deleting ? 'DELETE' : album ? 'PATCH' : 'POST',
        deleting ? undefined : {name:input.value.trim()});
      dialog.close();
      onSaved(result);
    } catch (error) {
      $('albumError').textContent = error.message;
      if (!deleting) input.select();
    } finally {
      save.disabled = $('deleteAlbum').disabled = false;
    }
  };
  dialog.showModal();
  input.select();
}
