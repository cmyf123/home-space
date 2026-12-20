import {api} from './common.js';
import {icon} from './icons.js';
import {isVideo} from './library.js';

const $ = id => document.getElementById(id);

export function fillAlbumSelect(select, albums, albumId) {
  select.replaceChildren(new Option('未分类', ''), ...albums.map(album => new Option(album.name, album.id)));
  select.value = albums.some(album => album.id === albumId) ? albumId : '';
}

function albumButtons({albums, items}, select) {
  const all = {name:'全部照片', count:0};
  const groups = new Map(albums.map(album => [album.id, {...album, count:0}]));
  groups.set(null, {id:null, name:'未分类', count:0});
  for (const item of items) {
    if (isVideo(item)) continue;
    all.count++;
    const group = groups.get(item.album_id);
    if (!group) continue;
    group.count++;
    // The first photo is the latest upload, independent of the current sort or search.
    if (!group.cover && group.id) group.cover = item.id;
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
      art.innerHTML = icon(group === all ? 'grid' : group.id ? 'album' : 'photo');
    }
    button.querySelector('strong').textContent = group.name;
    button.querySelector('small').textContent = group.count + ' 张';
    button.onclick = () => select(group.id);
    return button;
  });
}

// Keep the album buttons and keyboard focus intact when filtering or sorting photos.
let renderedAlbums;
export function renderAlbums(library, selected, select) {
  const list = $('albumList');
  list.hidden = !library.albums.length;
  if (list.hidden) return;
  if (renderedAlbums !== library.albums) {
    list.replaceChildren(...albumButtons(library, select));
    renderedAlbums = library.albums;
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

export function showAlbumForm(album, onSaved) {
  const dialog = $('albumDialog'), input = $('albumName'), save = $('saveAlbum');
  let deleting = false;
  $('albumTitle').textContent = album ? '管理相册' : '新建相册';
  input.value = album?.name || '';
  input.hidden = input.disabled = false;
  $('albumHint').textContent = '相册对全家可见，名称最多 60 个字符。';
  $('albumError').textContent = '';
  $('deleteAlbum').hidden = !album;
  save.textContent = album ? '保存' : '创建';
  save.classList.remove('red');
  $('deleteAlbum').onclick = () => {
    deleting = true;
    input.hidden = input.disabled = $('deleteAlbum').hidden = true;
    $('albumTitle').textContent = '删除相册';
    $('albumHint').textContent = '确定删除「' + album.name + '」吗？照片会保留在“未分类”中，全家仍可查看。';
    $('albumError').textContent = '';
    save.textContent = '确认删除';
    save.classList.add('red');
  };
  $('albumForm').onsubmit = async event => {
    event.preventDefault();
    if (save.disabled) return;
    save.disabled = $('deleteAlbum').disabled = true;
    try {
      const path = album ? '/api/albums/' + album.id : '/api/albums';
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
