/**
 * BahaXray: automatic "Altered or synthetic content" label on YouTube.
 *
 * What it does
 *   Every 5 minutes it looks at the newest uploads of the channel below and
 *   answers "Yes" to YouTube's altered-or-synthetic-content question on any
 *   video that does not have that answer yet.
 *
 * What it never does
 *   It does not publish, unpublish, rename, delete or re-schedule anything.
 *   Title, description, tags, privacy and publish time stay exactly as they are.
 *
 * Where it runs
 *   Inside the channel owner's own Google account (Google Apps Script).
 *   Nobody else, and no other tool, receives any access.
 *
 * One-time setup
 *   1. Services (+) -> "YouTube Data API v3" -> Add.
 *   2. Choose the function "install" -> Run -> allow the permissions.
 * To stop it later: run "uninstall".
 */

const CHANNEL_ID = 'UChjIeJYWzy68pVWzTz9OzeQ'; // youtube.com/@bahaxray
const LOOKBACK = 50;   // newest uploads checked on each run (one API page)
const MAX_TRIES = 3;   // attempts per video before it is left alone

/** Run once. Checks the account, starts the 5-minute timer, labels what exists. */
function install() {
  const channels = YouTube.Channels.list('id,snippet', { mine: true }).items || [];
  const owns = channels.some(function (c) { return c.id === CHANNEL_ID; });
  if (!owns) {
    const got = channels.map(function (c) { return c.snippet.title + ' (' + c.id + ')'; }).join(', ') || 'no channel';
    throw new Error('Wrong channel. The one you allowed is: ' + got +
      '. Run "resetAccount", then run "install" again and choose the @bahaxray channel.');
  }
  uninstall();
  ScriptApp.newTrigger('labelNewUploads').timeBased().everyMinutes(5).create();
  const n = labelNewUploads();
  console.log('DONE. The label robot is active for @bahaxray. Videos labelled just now: ' + n);
}

/** Only if install says "Wrong channel": forget the permission so Google asks again. */
function resetAccount() {
  ScriptApp.invalidateAuth();
}

/** Stops the robot. Labels already set stay on the videos. */
function uninstall() {
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
}

/** The timer calls this. Returns how many videos it labelled. */
function labelNewUploads() {
  const uploads = 'UU' + CHANNEL_ID.slice(2); // the channel's "uploads" playlist
  var items = [];
  try {
    items = YouTube.PlaylistItems.list('contentDetails',
      { playlistId: uploads, maxResults: LOOKBACK }).items || [];
  } catch (e) {
    if (/playlistNotFound|404/.test(String(e))) return 0; // channel has no uploads yet
    throw e;
  }
  const ids = items.map(function (i) { return i.contentDetails.videoId; });
  if (!ids.length) return 0;

  const store = PropertiesService.getScriptProperties();
  const old = JSON.parse(store.getProperty('tries') || '{}');
  const tries = {};
  ids.forEach(function (id) { if (old[id]) tries[id] = old[id]; });

  const videos = YouTube.Videos.list('status', { id: ids.join(',') }).items || [];
  var done = 0;
  const errors = [];

  videos.forEach(function (v) {
    const s = v.status || {};
    if (s.containsSyntheticMedia === true) { delete tries[v.id]; return; }
    if ((tries[v.id] || 0) >= MAX_TRIES) return;

    // videos.update replaces every editable field of "status", so each one is
    // sent back with the value it already has. Only containsSyntheticMedia changes.
    const next = { privacyStatus: s.privacyStatus, containsSyntheticMedia: true };
    if (s.license) next.license = s.license;
    if (typeof s.embeddable === 'boolean') next.embeddable = s.embeddable;
    if (typeof s.publicStatsViewable === 'boolean') next.publicStatsViewable = s.publicStatsViewable;
    if (typeof s.selfDeclaredMadeForKids === 'boolean') next.selfDeclaredMadeForKids = s.selfDeclaredMadeForKids;
    if (s.privacyStatus === 'private' && s.publishAt && new Date(s.publishAt) > new Date()) {
      next.publishAt = s.publishAt; // keep the scheduled publish time
    }

    try {
      const res = YouTube.Videos.update({ id: v.id, status: next }, 'status');
      if (!res || !res.status || res.status.containsSyntheticMedia !== true) {
        throw new Error('YouTube accepted the update but the label is still off');
      }
      delete tries[v.id];
      done++;
      console.log('labelled ' + v.id);
    } catch (e) {
      tries[v.id] = (tries[v.id] || 0) + 1;
      errors.push(v.id + ' (try ' + tries[v.id] + '/' + MAX_TRIES + '): ' + e);
    }
  });

  store.setProperty('tries', JSON.stringify(tries));
  if (errors.length) throw new Error('Could not label: ' + errors.join(' | '));
  return done;
}
