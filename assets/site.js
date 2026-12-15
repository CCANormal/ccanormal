// Calvary Christian Academy: the one script for every page.
(function () {
  var doc = document, root = doc.documentElement;
  root.classList.add('js');

  // Mobile menu
  var top = doc.querySelector('.top'), btn = doc.querySelector('.menu-btn');
  if (btn) {
    var setMenu = function (open) {
      top.classList.toggle('open', open);
      btn.setAttribute('aria-expanded', open);
    };
    btn.addEventListener('click', function () { setMenu(!top.classList.contains('open')); });
    doc.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && top.classList.contains('open')) { setMenu(false); btn.focus(); }
    });
    doc.addEventListener('click', function (e) { if (!top.contains(e.target)) setMenu(false); });
    doc.querySelectorAll('.sub-btn').forEach(function (b) {
      b.addEventListener('click', function () {
        b.setAttribute('aria-expanded', b.parentNode.classList.toggle('open'));
      });
    });
  }

  // YouTube: load the player only when someone presses play
  doc.querySelectorAll('.yt').forEach(function (b) {
    b.addEventListener('click', function () {
      var f = doc.createElement('iframe');
      f.src = 'https://www.youtube-nocookie.com/embed/' + b.dataset.yt + '?autoplay=1&rel=0';
      f.title = b.dataset.title;
      f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      f.allowFullscreen = true;
      var box = doc.createElement('div');
      box.className = 'yt';
      box.appendChild(f);
      b.replaceWith(box);
    }, { once: true });
  });

  // Homepage slideshow: the first photo is in the HTML, the rest load after the page
  var show = doc.querySelector('.slides');
  if (show) {
    var slides = [].slice.call(show.querySelectorAll('.slide')), at = 0, timer, busy = false;
    var calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    var pauseBtn = show.querySelector('.pause');
    var fill = function (slide) {
      slide.querySelectorAll('[data-srcset]').forEach(function (el) {
        el.srcset = el.dataset.srcset;
        el.removeAttribute('data-srcset');
      });
      var img = slide.querySelector('img');
      if (img.dataset.src) { img.src = img.dataset.src; img.removeAttribute('data-src'); }
      return img.decode ? img.decode().catch(function () {}) : Promise.resolve();
    };
    var go = function (n) {
      if (busy) return;
      var to = (n + slides.length) % slides.length;
      busy = true;
      fill(slides[to]).then(function () { // swap only once the photo is ready, so it never flashes blank
        slides[at].classList.remove('on');
        slides[to].classList.add('on');
        at = to;
        busy = false;
        fill(slides[(at + 1) % slides.length]);
      });
    };
    var stop = function () { clearInterval(timer); timer = 0; };
    var play = function () {
      if (timer || calm || pauseBtn.getAttribute('aria-pressed') === 'true') return;
      timer = setInterval(function () { if (!doc.hidden) go(at + 1); }, 5000);
    };
    if (calm) pauseBtn.hidden = true;
    show.querySelector('.prev').addEventListener('click', function () { stop(); go(at - 1); play(); });
    show.querySelector('.next').addEventListener('click', function () { stop(); go(at + 1); play(); });
    pauseBtn.addEventListener('click', function () {
      var paused = pauseBtn.getAttribute('aria-pressed') !== 'true';
      pauseBtn.setAttribute('aria-pressed', paused);
      paused ? stop() : play();
    });
    show.addEventListener('mouseenter', stop);
    show.addEventListener('mouseleave', play);
    show.addEventListener('focusin', stop);
    show.addEventListener('focusout', play);
    var x0 = null;
    show.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; }, { passive: true });
    show.addEventListener('touchend', function (e) {
      var dx = e.changedTouches[0].clientX - x0;
      if (Math.abs(dx) > 40) { stop(); go(at + (dx < 0 ? 1 : -1)); play(); }
    }, { passive: true });
    addEventListener('load', function () { fill(slides[1]); play(); });
  }

  // Analytics: real site only, and after the page has finished loading
  if (/(^|\.)ccanormal\.org$/.test(location.hostname)) {
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { dataLayer.push(arguments); };
    gtag('js', new Date());
    gtag('config', 'G-6S174RGH3N', { link_attribution: true });
    var add = function (src) {
      var s = doc.createElement('script');
      s.async = true;
      s.src = 'https://www.googletagmanager.com/' + src;
      doc.head.appendChild(s);
    };
    addEventListener('load', function () {
      add('gtag/js?id=G-6S174RGH3N');
      dataLayer.push({ 'gtm.start': Date.now(), event: 'gtm.js' });
      add('gtm.js?id=GTM-TXRHNGPF');
    });
  }
})();
