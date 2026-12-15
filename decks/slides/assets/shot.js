document.documentElement.style.background = '#fff';
document.body.style.cssText = 'padding:0;margin:0;background:#fff';
document.querySelectorAll('.frame').forEach(function (f) {
  f.style.cssText = 'position:static;margin:0;width:1280px;height:0';
});
document.querySelectorAll('.slide').forEach(function (s) {
  s.style.cssText = 'position:fixed;left:0;top:0';
});
