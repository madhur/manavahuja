(function () {
  'use strict';
  var PLAT = { lichess: 'Lichess', chesscom: 'Chess.com' };

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function $(id) { return document.getElementById(id); }
  function empty(target, msg) { target.replaceChildren(el('p', 'empty', msg)); }
  function load(url) {
    return fetch(url, { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error(url + ' ' + r.status);
      return r.json();
    }).catch(function (e) { console.warn('Could not load', url, e.message); return null; });
  }
  function safeUrl(u) { return /^https:\/\//.test(u || '') ? u : null; }

  function renderProfiles(platforms) {
    var box = $('profile-links'), first = true;
    Object.keys(PLAT).forEach(function (k) {
      var p = platforms[k], u = p && safeUrl(p.profile_url);
      if (!u) return;
      var a = el('a', 'btn' + (first ? '' : ' alt'), PLAT[k]);
      a.href = u; a.rel = 'noopener'; a.target = '_blank';
      box.appendChild(a); first = false;
    });
  }

  var MAIN = ['rapid', 'blitz', 'bullet', 'classical', 'daily'];
  var PROV_TIP = 'Provisional rating: based on few games, so it may change quickly.';

  function renderRatings(platforms) {
    var box = $('ratings-body'), items = [], anyProv = false;
    box.replaceChildren();
    Object.keys(PLAT).forEach(function (k) {
      var p = platforms[k];
      if (!p || !p.ratings) return;
      p.ratings.forEach(function (r) { items.push({ k: k, r: r }); });
    });
    // Main time controls first, rare variants last (stable within each group).
    items = items.map(function (it, i) { it.i = i; return it; }).sort(function (x, y) {
      var gx = MAIN.indexOf(x.r.mode) === -1 ? 1 : 0, gy = MAIN.indexOf(y.r.mode) === -1 ? 1 : 0;
      return gx - gy || x.i - y.i;
    });
    items.forEach(function (it) {
      var r = it.r, c = el('div', 'card');
      c.appendChild(el('div', 'label', r.mode.replace(/([A-Z])/g, ' $1') + ' · ' + PLAT[it.k]));
      var num = el('div', 'rating', r.rating + (r.provisional ? '?' : ''));
      if (r.provisional) { num.title = PROV_TIP; anyProv = true; }
      c.appendChild(num);
      c.appendChild(el('div', 'sub', r.games + (r.games === 1 ? ' game' : ' games') + (r.provisional ? ' · provisional' : '')));
      box.appendChild(c);
    });
    if (!items.length) return empty(box, 'Ratings are unavailable right now.');
    var old = $('ratings-legend');
    if (old) old.remove();
    if (anyProv) {
      var lg = el('p', 'legend', '? = provisional rating, based on only a few games. It will settle as more games are played.');
      lg.id = 'ratings-legend';
      box.insertAdjacentElement('afterend', lg);
    }
  }

  function renderRecord(platforms) {
    var box = $('record-body'), w = 0, l = 0, d = 0;
    Object.keys(platforms).forEach(function (k) {
      var r = platforms[k] && platforms[k].record;
      if (r) { w += r.win || 0; l += r.loss || 0; d += r.draw || 0; }
    });
    var t = w + l + d;
    if (!t) return empty(box, 'No record available yet.');
    var bar = el('div', 'bar');
    bar.setAttribute('role', 'img');
    bar.setAttribute('aria-label', w + ' wins, ' + d + ' draws, ' + l + ' losses');
    [['w', w], ['d', d], ['l', l]].forEach(function (s) {
      var sp = el('span', s[0]); sp.style.width = (s[1] / t * 100) + '%'; bar.appendChild(sp);
    });
    var lg = el('div', 'legend');
    [['w', 'Wins', w, 'var(--win)'], ['d', 'Draws', d, 'var(--draw)'], ['l', 'Losses', l, 'var(--loss)']].forEach(function (s) {
      var i = el('span'); var dot = el('span', 'dot'); dot.style.background = s[3];
      i.appendChild(dot); i.appendChild(document.createTextNode(s[1] + ' ')); i.appendChild(el('b', null, s[2]));
      lg.appendChild(i);
    });
    var tot = el('span'); tot.appendChild(document.createTextNode('Total ')); tot.appendChild(el('b', null, t)); lg.appendChild(tot);
    box.replaceChildren(bar, lg);
  }

  function fmtDate(iso) {
    var d = new Date(iso);
    return isNaN(d) ? '' : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
  }

  function renderMatches(recent) {
    var box = $('matches-body');
    if (!recent || !recent.length) return empty(box, 'No recent games to show.');
    var table = el('table'), thead = el('thead'), hr = el('tr');
    ['Date', 'Opponent', 'Colour', 'Result', 'Time', 'Opening', 'Game'].forEach(function (h) { hr.appendChild(el('th', null, h)); });
    thead.appendChild(hr); table.appendChild(thead);
    var tb = el('tbody');
    recent.forEach(function (g) {
      var tr = el('tr');
      function cell(label, content, cls) {
        var td = el('td', cls); td.setAttribute('data-label', label);
        td.appendChild(typeof content === 'string' ? document.createTextNode(content) : content);
        tr.appendChild(td); return td;
      }
      cell('Date', fmtDate(g.date));
      var opp = g.opponent + (g.opponent_rating ? ' (' + g.opponent_rating + ')' : '');
      cell('Opponent', opp);
      cell('Colour', g.color || '', 'cap');
      cell('Result', el('span', 'chip ' + g.result, g.result));
      var tc = g.time_class ? g.time_class.charAt(0).toUpperCase() + g.time_class.slice(1) : '';
      cell('Time', tc + ' · ' + (PLAT[g.platform] || ''));
      cell('Opening', g.opening || '—', 'muted');
      var u = safeUrl(g.url);
      if (u) { var a = el('a', null, 'View'); a.href = u; a.rel = 'noopener'; a.target = '_blank'; cell('Game', a); }
      else cell('Game', '—');
      tb.appendChild(tr);
    });
    table.appendChild(tb);
    box.replaceChildren(table);
  }

  function renderTrophies(list) {
    var box = $('trophies-body');
    if (!Array.isArray(list) || !list.length) return empty(box, 'More trophies coming soon.');
    box.replaceChildren();
    list.forEach(function (a) {
      var c = el('article', 'trophy'), h = el('h3', null, a.title || 'Untitled');
      if (a.placeholder) h.appendChild(el('span', 'badge', 'sample'));
      c.appendChild(h);
      var meta = [a.event, a.date].filter(Boolean).join(' · ');
      if (meta) c.appendChild(el('div', 'muted', meta));
      if (a.description) c.appendChild(el('p', null, a.description));
      if (a.image && /^(assets\/|https:\/\/)/.test(a.image)) {
        var im = el('img'); im.src = a.image; im.alt = a.title || ''; im.loading = 'lazy'; c.appendChild(im);
      }
      box.appendChild(c);
    });
  }

  Promise.all([load('data/chess.json'), load('data/achievements.json')]).then(function (res) {
    var chess = res[0], ach = res[1];
    var platforms = (chess && chess.platforms) || {};
    renderProfiles(platforms);
    renderRatings(platforms);
    renderRecord(platforms);
    renderMatches(chess && chess.recent);
    renderTrophies(ach);
    var up = $('updated');
    var d = chess && chess.updated ? new Date(chess.updated) : null;
    up.textContent = d && !isNaN(d) ? 'Last updated: ' + d.toLocaleString() : 'Chess data unavailable right now.';
  });
})();
