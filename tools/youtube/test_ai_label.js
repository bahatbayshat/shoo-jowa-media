// Offline tests for ai_label.gs: runs the script in a sandbox with mocked
// Google services. Usage: node tools/youtube/test_ai_label.js
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const SRC = fs.readFileSync(path.join(__dirname, 'ai_label.gs'), 'utf8');
const CH = 'UChjIeJYWzy68pVWzTz9OzeQ';
const future = new Date(Date.now() + 3600e3).toISOString();
const past = new Date(Date.now() - 3600e3).toISOString();

function world(opts) {
  const w = {
    videos: opts.videos || {},           // id -> status
    order: opts.order || Object.keys(opts.videos || {}),
    mine: opts.mine || [{ id: CH, snippet: { title: 'bahaxray' } }],
    noPlaylist: !!opts.noPlaylist,
    stick: opts.stick !== false,          // false = update is accepted but flag stays off
    failUpdate: opts.failUpdate || {},    // id -> error message
    props: Object.assign({}, opts.props),
    triggers: opts.triggers || [],
    updates: [], logs: [], calls: { playlist: 0, list: 0 },
  };
  const ctx = {
    console: { log: (m) => w.logs.push(String(m)) },
    YouTube: {
      Channels: { list: () => ({ items: w.mine }) },
      PlaylistItems: {
        list: (part, q) => {
          w.calls.playlist++;
          assert.strictEqual(part, 'contentDetails');
          assert.strictEqual(q.playlistId, 'UU' + CH.slice(2));
          if (w.noPlaylist) throw new Error('API call to youtube.playlistItems.list failed with error: playlistNotFound');
          return { items: w.order.map((id) => ({ contentDetails: { videoId: id } })) };
        },
      },
      Videos: {
        list: (part, q) => {
          w.calls.list++;
          assert.strictEqual(part, 'status');
          return { items: q.id.split(',').map((id) => ({ id, status: JSON.parse(JSON.stringify(w.videos[id])) })) };
        },
        update: (res, part) => {
          assert.strictEqual(part, 'status');
          w.updates.push(JSON.parse(JSON.stringify(res)));
          if (w.failUpdate[res.id]) throw new Error(w.failUpdate[res.id]);
          // Mimic the API: every mutable status field is replaced by the request body.
          const before = w.videos[res.id];
          const after = { uploadStatus: before.uploadStatus, madeForKids: before.madeForKids };
          Object.assign(after, res.status);
          if (!w.stick) after.containsSyntheticMedia = false;
          w.videos[res.id] = after;
          return { id: res.id, status: JSON.parse(JSON.stringify(after)) };
        },
      },
    },
    ScriptApp: {
      getProjectTriggers: () => w.triggers.slice(),
      deleteTrigger: (t) => { w.triggers = w.triggers.filter((x) => x !== t); },
      invalidateAuth: () => { w.authReset = true; },
      newTrigger: (fn) => ({ timeBased: () => ({ everyMinutes: (n) => ({ create: () => { w.triggers.push({ fn, n }); } }) }) }),
    },
    PropertiesService: {
      getScriptProperties: () => ({
        getProperty: (k) => (k in w.props ? w.props[k] : null),
        setProperty: (k, v) => { w.props[k] = v; },
      }),
    },
    JSON, Date, String, Object, Error,
  };
  vm.createContext(ctx);
  vm.runInContext(SRC, ctx, { filename: 'ai_label.gs' });
  w.run = (name) => vm.runInContext(name + '()', ctx);
  return w;
}

const base = { uploadStatus: 'processed', license: 'youtube', embeddable: true, publicStatsViewable: true, madeForKids: false, selfDeclaredMadeForKids: false };
let n = 0;
function test(name, fn) { fn(); n++; console.log('ok  ' + name); }

test('scheduled private video: labelled, schedule and every other field kept', () => {
  const w = world({ videos: { a: Object.assign({}, base, { privacyStatus: 'private', publishAt: future }) } });
  assert.strictEqual(w.run('labelNewUploads'), 1);
  assert.deepStrictEqual(w.updates[0], { id: 'a', status: { privacyStatus: 'private', containsSyntheticMedia: true, license: 'youtube', embeddable: true, publicStatsViewable: true, selfDeclaredMadeForKids: false, publishAt: future } });
  assert.strictEqual(w.videos.a.privacyStatus, 'private');
  assert.strictEqual(w.videos.a.publishAt, future);
});

test('public video without the label (back-fill): labelled, stays public, no publishAt sent', () => {
  const w = world({ videos: { b: Object.assign({}, base, { privacyStatus: 'public', publishAt: past }) } });
  assert.strictEqual(w.run('labelNewUploads'), 1);
  assert.strictEqual(w.updates[0].status.privacyStatus, 'public');
  assert.ok(!('publishAt' in w.updates[0].status));
  assert.strictEqual(w.videos.b.containsSyntheticMedia, true);
});

test('private draft with no schedule: labelled, stays private, never published', () => {
  const w = world({ videos: { c: Object.assign({}, base, { privacyStatus: 'private' }) } });
  assert.strictEqual(w.run('labelNewUploads'), 1);
  assert.strictEqual(w.videos.c.privacyStatus, 'private');
  assert.ok(!('publishAt' in w.updates[0].status));
});

test('already labelled video: no write at all', () => {
  const w = world({ videos: { d: Object.assign({}, base, { privacyStatus: 'public', containsSyntheticMedia: true }) } });
  assert.strictEqual(w.run('labelNewUploads'), 0);
  assert.strictEqual(w.updates.length, 0);
});

test('second run after success is a no-op (idempotent)', () => {
  const w = world({ videos: { e: Object.assign({}, base, { privacyStatus: 'unlisted' }) } });
  assert.strictEqual(w.run('labelNewUploads'), 1);
  assert.strictEqual(w.run('labelNewUploads'), 0);
  assert.strictEqual(w.updates.length, 1);
  assert.strictEqual(w.videos.e.privacyStatus, 'unlisted');
});

test('channel with no uploads yet (playlistNotFound): returns 0, no error', () => {
  const w = world({ noPlaylist: true });
  assert.strictEqual(w.run('labelNewUploads'), 0);
});

test('label that does not stick: reported, retried 3 times, then left alone', () => {
  const w = world({ stick: false, videos: { f: Object.assign({}, base, { privacyStatus: 'public' }) } });
  for (let i = 1; i <= 3; i++) {
    assert.throws(() => w.run('labelNewUploads'), /try \d\/3/);
    assert.strictEqual(JSON.parse(w.props.tries).f, i);
  }
  assert.strictEqual(w.run('labelNewUploads'), 0);       // 4th run: quiet, no more writes
  assert.strictEqual(w.updates.length, 3);
});

test('one failing video does not block the others', () => {
  const w = world({ failUpdate: { g: 'forbidden' }, videos: {
    g: Object.assign({}, base, { privacyStatus: 'public' }),
    h: Object.assign({}, base, { privacyStatus: 'public' }) } });
  assert.throws(() => w.run('labelNewUploads'), /g \(try 1\/3\)/);
  assert.strictEqual(w.videos.h.containsSyntheticMedia, true);
  assert.ok(!w.videos.g.containsSyntheticMedia);
});

test('retry counters of videos that left the newest-50 window are dropped', () => {
  const w = world({ props: { tries: JSON.stringify({ gone: 3 }) }, videos: { i: Object.assign({}, base, { privacyStatus: 'public' }) } });
  w.run('labelNewUploads');
  assert.deepStrictEqual(JSON.parse(w.props.tries), {});
});

test('install: right account -> exactly one 5-minute timer, existing videos labelled', () => {
  const w = world({ triggers: [{ fn: 'old', n: 1 }], videos: { j: Object.assign({}, base, { privacyStatus: 'private', publishAt: future }) } });
  w.run('install');
  assert.deepStrictEqual(w.triggers, [{ fn: 'labelNewUploads', n: 5 }]);
  assert.strictEqual(w.videos.j.containsSyntheticMedia, true);
  assert.ok(/DONE/.test(w.logs[w.logs.length - 1]));
});

test('install: wrong channel chosen -> clear error, no timer, no write', () => {
  const w = world({ mine: [{ id: 'UCNpT88Fm0_o3gfAHKLxjb8Q', snippet: { title: 'BirdBit' } }], videos: { k: Object.assign({}, base, { privacyStatus: 'public' }) } });
  assert.throws(() => w.run('install'), /Wrong channel.*BirdBit.*resetAccount/);
  assert.strictEqual(w.triggers.length, 0);
  assert.strictEqual(w.updates.length, 0);
});

test('resetAccount forgets the permission so Google asks again', () => {
  const w = world({});
  w.run('resetAccount');
  assert.strictEqual(w.authReset, true);
});

test('uninstall removes the timer', () => {
  const w = world({ triggers: [{ fn: 'labelNewUploads', n: 5 }] });
  w.run('uninstall');
  assert.strictEqual(w.triggers.length, 0);
});

console.log('\n' + n + ' tests passed');
