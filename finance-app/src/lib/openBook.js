/** Opens the cover that index.html shows while the installed app starts. Does nothing without one. */
export const openBook = () => {
  const cover = document.getElementById('cover')
  if (!cover || cover.classList.contains('opening')) return
  // Long enough to be seen when the app is ready at once
  setTimeout(() => {
    cover.classList.add('opening')
    setTimeout(() => cover.remove(), 800)
  }, Math.max(0, 650 - performance.now()))
}
