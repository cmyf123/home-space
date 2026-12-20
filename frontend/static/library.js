export const isVideo = item => item.duration != null;
export const episodeOrder = (a, b) => a.season - b.season || a.episode - b.episode;
export const episodeLabel = item => `第${item.season}季 第${item.episode}集`;

function normalize(value) {
  return value.normalize('NFKC').toLowerCase().trim();
}

export function matches(item, query) {
  const fields = [item.title + item.ext, item.filename];
  if (item.series) {
    const two = n => String(n).padStart(2, '0');
    fields.push(item.series, episodeLabel(item), 'S' + two(item.season) + 'E' + two(item.episode));
  }
  const text = normalize(fields.join(' '));
  return normalize(query).split(/\s+/).every(word => text.includes(word));
}

// The API returns the newest files first. A show occupies its latest upload's slot.
export function groupShows(items) {
  const groups = new Map(), result = [];
  for (const item of items) {
    if (!item.series) {
      result.push(item);
      continue;
    }
    if (!groups.has(item.series)) {
      const group = {title:item.series, id:item.id, created:item.created, size:0, seasons:new Set(), count:0};
      result.push(group);
      groups.set(item.series, group);
    }
    const group = groups.get(item.series);
    group.seasons.add(item.season);
    group.size += item.size;
    group.count++;
  }
  return result;
}

export function selectItems(items, {tab, series, season, query, sort, collectionId}) {
  let result = items.filter(item => {
    if (tab === 'file' && (!item.is_file || (collectionId !== undefined && item.file_folder_id !== collectionId))) return false;
    if (tab === 'photo' && (item.is_file || isVideo(item) || (collectionId !== undefined && item.album_id !== collectionId))) return false;
    if (tab === 'movie' && (!isVideo(item) || item.series)) return false;
    if (tab === 'heart' && (!item.favorite || (collectionId !== undefined && item.folder_id !== collectionId))) return false;
    if (tab === 'tv' && !item.series) return false;
    if (series && (item.series !== series || item.season !== season)) return false;
    return !query || matches(item, query);
  });
  if (series) return result.sort(episodeOrder);
  if (!query && (tab === 'home' || tab === 'tv')) result = groupShows(result);
  if (sort === 'name') result.sort((a,b) => a.title.localeCompare(b.title, 'zh', {numeric:true}));
  if (sort === 'large') result.sort((a,b) => b.size - a.size);
  if (sort === 'old') result.reverse();
  return result;
}
