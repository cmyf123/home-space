export function date(item) {
  const day = item.sample ? item.created : new Date(item.created).toLocaleDateString('sv-SE');
  return day.replaceAll('-', '.');
}
export function bytes(value) {
  let unit = 0;
  while (value >= 1024 && unit < 4) { value /= 1024; unit++; }
  return Number(value.toFixed(1)) + ' ' + ['B','KB','MB','GB','TB'][unit];
}

export async function api(path, method = 'GET', body) {
  const result = await fetch(path, {
    method, body: JSON.stringify(body),
    headers: {'X-Home-Space':'1', 'Content-Type':'application/json'}
  });
  if (result.status === 204) return;
  const data = await result.json().catch(() => null);
  if (!result.ok || !data) {
    const error = new Error(data?.error || (result.status === 404 ? '文件已被移除，请刷新页面' : '媒体服务暂不可用'));
    error.status = result.status;
    throw error;
  }
  return data;
}

export function prepareDelete(removing, item, label, warning, confirm, canDeleteBackup) {
  const checkbox = document.getElementById('deleteBackup');
  document.getElementById('backupChoice').hidden = !removing || !!item.sample || !canDeleteBackup;
  checkbox.checked = false;
  checkbox.parentElement.lastChild.textContent = item.is_file ? '同时删除备份中的文件' : '同时删除备份中的原件和封面';
  if (!removing) return;
  checkbox.onchange = () => {
    const detail = item.sample ? '只移除示例记录。' : checkbox.checked
      ? '主存储和备份中的文件都将删除，无法撤销。'
      : '删除后全家都将无法在媒体库中访问此文件，已有备份会保留。';
    warning.textContent = '确定从家庭媒体库删除「' + label + '」吗？' + detail;
    confirm.textContent = checkbox.checked ? '删除两份文件' : '确认删除';
  };
  checkbox.onchange();
}
