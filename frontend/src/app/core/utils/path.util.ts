function normalize(path: string): string {
  return path.replace(/\\/g, '/').replace(/\/+$/, '');
}

export function toRepoRelativePath(
  repoRoot: string | null | undefined,
  absolutePath: string,
): string {
  const target = normalize(absolutePath);
  const root = repoRoot ? normalize(repoRoot) : '';
  if (!root) return target;

  const rootLower = root.toLowerCase();
  const targetLower = target.toLowerCase();
  if (targetLower === rootLower) return '';
  if (targetLower.startsWith(`${rootLower}/`)) {
    return target.slice(root.length + 1);
  }
  return target;
}
