import { extractYouTubeVideoId, isYouTubeHost } from './youtube-url.js';

export function parseVideoSource(input) {
  const value = String(input ?? '').trim();
  const videoId = extractYouTubeVideoId(value);
  if (videoId) {
    return {
      kind: 'youtube',
      videoId,
      key: videoId,
      url: `https://www.youtube.com/watch?v=${videoId}`,
    };
  }

  let url;
  try {
    url = new URL(value);
  } catch {
    return null;
  }

  if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password) {
    return null;
  }
  if (isYouTubeHost(url.hostname)) return null;

  url.hash = '';
  return { kind: 'file', key: `url:${url.href}`, url: url.href };
}

export function sourceInputFromSearch(search) {
  const params = new URLSearchParams(search);
  return params.get('url')?.trim() || null;
}

export function searchForSource(source) {
  return `?${new URLSearchParams({ url: source.url })}`;
}

// 手元の動画ファイル（W281）。中身はどこにも送らず、blob: の URL で端末の中だけで再生する。
// ★blob: の URL は開くたびに変わるので、続きの表示位置は「名前と大きさ」で見分ける。
//   同じ名前・同じ大きさのファイルなら、前に見ていた所から始まる。
export function localFileKey(file) {
  return `local:${file.name}:${file.size}`;
}

export function isLikelyVideoFile(file) {
  if (!file) return false;
  if (String(file.type).startsWith('video/')) return true;
  // iPhone の「ファイル」や一部のブラウザは、.mov などの種類（type）を空で渡す
  return /\.(mp4|m4v|mov|hevc|webm|mkv|3gp)$/i.test(String(file.name));
}

export function localFileSource(file, createObjectURL = (f) => URL.createObjectURL(f)) {
  return {
    kind: 'file',
    local: true,
    key: localFileKey(file),
    name: file.name,
    size: file.size,
    type: file.type,
    url: createObjectURL(file),
  };
}
