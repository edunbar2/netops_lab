/** Small things that only this browser remembers or does. */

export function switchTheme() {
  const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = theme;
  localStorage.setItem('theme', theme);
}

export const lastTrack = {
  get: () => localStorage.getItem('last-track'),
  set: (id: string) => localStorage.setItem('last-track', id)
};

export async function copyText(text: string): Promise<boolean> {
  // Browsers only offer the clipboard on https and localhost, so other addresses need the old way.
  if (navigator.clipboard) {
    return navigator.clipboard.writeText(text).then(
      () => true,
      () => false
    );
  }
  const field = Object.assign(document.createElement('textarea'), { value: text });
  field.style.position = 'fixed';
  document.body.append(field);
  field.select();
  const copied = document.execCommand('copy');
  field.remove();
  return copied;
}
