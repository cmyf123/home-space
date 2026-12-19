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
  if (result.status === 404) throw new Error('文件已被移除，请刷新页面');
  const data = await result.json().catch(() => null);
  if (!result.ok || !data) {
    const error = new Error(data?.error || '媒体服务暂不可用');
    error.status = result.status;
    throw error;
  }
  return data;
}
