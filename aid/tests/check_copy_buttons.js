// The copy buttons and the rows of the tab "In Exact invoeren", checked in a real browser. No test of the suite runs a browser: the suite pins
// the parts of the page's script and style (aid/tests/test_view_enter.py), and this file is the check of what the buyer sees. Run it
// by hand on the made-up set before a change of the tab's table, script or style (aid/review/enter.py, aid/review/view_enter.py) is merged.
//
// It needs Node with the package playwright and its Chromium, and the review page of a FRESH made-up demo folder, since the check
// marks one row as entered:
//
//     python3 -m aid.demo --out demo
//     python3 -m aid.review --settings demo/settings.json        (leave it running)
//     node aid/tests/check_copy_buttons.js http://127.0.0.1:7860 [a folder for the screenshots]
//
// It prints one line per check and ends with exit code 1 when one fails. It names no address but the page's own, which is given
// to it, and it sends nothing anywhere.
const { chromium } = require('playwright');

const origin = (process.argv[2] || 'http://127.0.0.1:7860').replace(/\/$/, '');
const shots = process.argv[3] || null;
let failed = 0;
const check = (name, ok, got) => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${ok ? '' : ' :: ' + JSON.stringify(got)}`);
  if (!ok) failed += 1;
};

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 }, deviceScaleFactor: 1 });
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin });
  const page = await context.newPage();
  const errors = [];
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('pageerror', (error) => errors.push('pageerror: ' + error.message));
  const shot = async (name) => { if (shots) await page.screenshot({ path: `${shots}/${name}.png` }); };
  const clipboard = () => page.evaluate(() => navigator.clipboard.readText());
  const said = () => page.textContent('#hand-copy-said');
  // each row of the table: whether it names a group of changes or is a change, its words, its tick, and the copy buttons on screen, each with
  // its name in the language of the page and the text it copies
  const rows = () => page.$$eval('#hand-table tbody tr:is(.is-group, .ia-enter-row)', (all) => all.map((row) => {
    const lang = document.documentElement.lang;
    const inLanguage = (node) => (node.querySelector(`[lang="${lang}"]`) || node).textContent.trim();
    return { group: row.classList.contains('is-group'), checked: row.querySelector('input').checked, name: inLanguage(row.querySelector('label')),
      buttons: Array.from(row.querySelectorAll('.ia-enter-copy')).filter((one) => one.offsetParent).map((one) => [inLanguage(one.querySelector('.ia-sr')), one.dataset.copy]) };
  }));
  const button = (words) => page.locator('#hand-table').getByRole('button', { name: words, exact: true });
  const same = (left, right) => JSON.stringify(left) === JSON.stringify(right);
  const copied = () => page.$$eval('#hand-table .ia-enter-copy.copied', (all) => all.filter((one) => one.offsetParent).map((one) => one.dataset.copy));
  const reads = (text) => page.waitForFunction((words) => document.getElementById('hand-copy-said').textContent === words, text);
  // a switch of the language changes the words of the copy buttons and draws the table again: what comes next waits for both
  const switchTo = async (language, words) => {
    const drawn = await page.getAttribute('#hand-table [data-read]', 'data-read');
    await page.locator('.language-switch label', { hasText: language }).click();
    await page.waitForFunction(([before, start]) => document.querySelector('#hand-table [data-read]').dataset.read !== before
      && document.getElementById('hand-copy-data').dataset.copied.startsWith(start), [drawn, words], { timeout: 30000 });
  };

  await page.goto(origin + '/', { waitUntil: 'domcontentloaded' });
  await page.getByRole('tab', { name: /In Exact invoeren/ }).click({ timeout: 120000 });       // on a busy computer the page needs its time to start
  await page.waitForSelector('#hand-table .ia-enter-copy', { timeout: 30000 });

  // the buttons of each row: an order with one change is one row, with the buttons of the order, the article and the value
  let got = await rows();
  check('three changes: two orders of one row each, and the article price under the row of its group', same(got.map((row) => row.group), [false, false, true, false]), got);
  check('the first order offers its number, the article and the new price', same(got[0].buttons, [
    ['Kopieer 250108, inkoopordernummer', '250108'], ['Kopieer KM-0801, artikelcode', 'KM-0801'], ['Kopieer 12,70, nieuwe waarde', '12,70']]), got[0]);
  check('the row with a week offers no value', same(got[1].buttons.map((one) => one[1]), ['250114', 'KM-1401']), got[1]);
  check('the article price offers the article and the price, no order', got[2].buttons.length === 0 && same(got[3].buttons.map((one) => one[1]), ['KM-0801', '12,70']), got.slice(2));
  const sizes = await page.$$eval('#hand-table .ia-enter-copy', (all) => all.filter((one) => one.offsetParent).map((one) => one.getBoundingClientRect()).filter((box) => box.width < 28 || box.height < 28).length);
  check('every copy button is at least 28 by 28 px', sizes === 0, sizes);
  const heights = await page.$$eval('#hand-table .is-alone.ia-enter-row', (all) => all.map((one) => Math.round(one.getBoundingClientRect().height)));
  check('a change of one row is about 48 px high', heights.length === 2 && heights.every((one) => one >= 44 && one <= 52), heights);
  check('the name of a tick box holds the row alone', got.every((row) => !/Kopieer/.test(row.name)), got.map((row) => row.name));
  await shot('copy_1366_nl');

  // a press copies the text, ticks nothing, and says so in the line that stays in view and on the button (for a moment, so the look at
  // the button starts before the press)
  const marked = page.waitForFunction(() => {
    const one = document.querySelector('#hand-table .ia-enter-copy.copied');
    return one && getComputedStyle(one.querySelector('.ia-icon-check')).visibility === 'visible' ? one.dataset.copy : false;
  }).then((found) => found.jsonValue(), () => null);
  await button('Kopieer 12,70, nieuwe waarde').first().click();
  await reads('Gekopieerd: 12,70');
  check('the clipboard holds the new price', (await clipboard()) === '12,70', await clipboard());
  const lines = () => page.$eval('#hand-copy-said', (line) => Math.round(line.offsetHeight / 18));
  check('the line stands with the buttons that stay in view', await page.$eval('#hand-copy-said', (line) => !!line.closest('#hand-actions')) && await lines() === 1, await lines());
  check('the pressed button shows a check', (await marked) === '12,70', await marked);
  got = await rows();
  check('no row is ticked by a press', got.every((row) => !row.checked), got.map((row) => row.checked));
  await shot('copy_pressed');
  await page.waitForFunction(() => !document.querySelector('#hand-table .ia-enter-copy.copied'));
  check('the button is as before after a moment', same((await rows())[0].buttons.map((one) => one[1]), ['250108', 'KM-0801', '12,70']));

  // the keyboard: from the tick box of an order, Tab reaches its button; Enter copies and the focus stays
  await page.locator('#hand-table .is-alone input').nth(1).focus();
  await page.keyboard.press('Tab');
  const focused = await page.evaluate(() => document.activeElement.dataset.copy);
  check('Tab goes from the box of an order to its button', focused === '250114', focused);
  await page.keyboard.press('Enter');
  await reads('Gekopieerd: 250114');
  check('Enter copies the order number', (await clipboard()) === '250114');
  check('the focus stays on the button', await page.evaluate(() => document.activeElement.dataset.copy) === '250114');
  check('still no row ticked', (await rows()).every((row) => !row.checked));
  await page.waitForFunction(() => !document.querySelector('#hand-table .ia-enter-copy.copied'));

  // a text with a dollar pattern is named in the line as it is
  await page.evaluate(() => { document.querySelector('#hand-table .ia-enter-copy').dataset.copy = "x$&y$'z"; });
  await page.locator('#hand-table .ia-enter-copy').first().click();
  await page.waitForFunction(() => document.getElementById('hand-copy-said').textContent.includes('x$'));
  check('a dollar sign in a code is no pattern', (await said()) === "Gekopieerd: x$&y$'z" && (await clipboard()) === "x$&y$'z", await said());
  await page.evaluate(() => { document.querySelector('#hand-table .ia-enter-copy').dataset.copy = '250108'; });

  // English: the buttons in the language of the page, with the decimal point
  await switchTo('English', 'Copied');
  got = await rows();
  check('English buttons', same(got[0].buttons, [['Copy 250108, purchase order number', '250108'],
    ['Copy KM-0801, item code', 'KM-0801'], ['Copy 12.70, new value', '12.70']]), got[0]);
  await button('Copy 12.70, new value').first().click();
  await reads('Copied: 12.70');
  check('and the English value is copied', (await clipboard()) === '12.70', await clipboard());
  await shot('copy_1366_en');
  await switchTo('Nederlands', 'Gekopieerd');
  await page.waitForFunction(() => !document.querySelector('#hand-table .ia-enter-copy.copied'));

  // where the browser gives no clipboard: the old way through a field works, and the focus comes back to the button
  await page.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new Error('refused')); });
  await button('Kopieer KM-1401, artikelcode').focus();
  await page.keyboard.press('Enter');
  await reads('Gekopieerd: KM-1401');
  check('the copy through a field of the page gives the focus back', await page.evaluate(() => document.activeElement.dataset.copy) === 'KM-1401');
  check('and leaves no field behind', await page.evaluate(() => document.querySelectorAll('body > textarea').length) === 0);
  await page.waitForFunction(() => !document.querySelector('#hand-table .ia-enter-copy.copied'));

  // where neither way works: the line says so, and the button shows no check
  await page.evaluate(() => { document.execCommand = () => false; });
  await button('Kopieer KM-0801, artikelcode').first().click();
  await page.waitForFunction(() => document.getElementById('hand-copy-said').classList.contains('refused'));
  check('a failed copy is said in the line', (await said()) === 'Kopiëren is niet gelukt. Typ KM-0801 over in Exact.' && await lines() <= 2, [await said(), await lines()]);
  check('and the button shows no check', same(await copied(), []), await copied());
  await shot('copy_failed');

  // a long list of prices: the line stays in view, the row that names the list stays under the head of the table while its prices scroll, and
  // what is reached with the keyboard hides under neither
  await page.evaluate(() => {
    const body = document.querySelector('#hand-table tr.is-group').parentElement, row = body.querySelector('.ia-enter-row');
    for (let n = 0; n < 30; n += 1) {
      const more = row.cloneNode(true);
      more.dataset.madeUp = 'yes';
      more.querySelector('input').dataset.value = `made-up-${n}`;
      body.appendChild(more);
    }
    document.execCommand = () => true;
  });
  await page.locator('#hand-table .ia-enter-row').nth(25).locator('.ia-enter-copy').first().click();
  await page.waitForFunction(() => !document.getElementById('hand-copy-said').classList.contains('refused'));
  const line = await page.$eval('#hand-copy-said', (one) => { const box = one.getBoundingClientRect(); return [box.top, box.bottom, window.innerHeight]; });
  check('in a long list the line is in view', line[0] >= 0 && line[1] <= line[2] && line[1] > line[0], line);
  const stuck = await page.evaluate(() => {
    const [head, group] = ['#hand-table thead', '#hand-table tr.is-group'].map((one) => document.querySelector(one).getBoundingClientRect());
    return [head.bottom, group.top, document.querySelector('#hand-table .ia-enter-frame').scrollTop];
  });
  check('the row of the list stands right under the head', stuck[2] > 0 && Math.abs(stuck[0] - stuck[1]) <= 1, stuck);
  check('and the page itself does not scroll', await page.evaluate(() => document.documentElement.scrollHeight <= window.innerHeight));
  await page.locator('#hand-table .ia-enter-row input').nth(28).focus();
  const hidden = [];
  for (let step = 0; step < 60; step += 1) {
    await page.keyboard.press('Shift+Tab');
    const at = await page.evaluate(() => {
      const one = document.activeElement, body = one.closest('#hand-table tbody'), named = body && body.querySelector('tr.is-group');
      if (!body) return null;
      const above = named && !named.contains(one) ? named : document.querySelector('#hand-table thead th');
      const box = one.getBoundingClientRect(), bar = above.getBoundingClientRect();
      return box.top < bar.bottom - 1 ? [one.dataset.copy || one.dataset.value || one.dataset.group, box.top, bar.bottom] : null;
    });
    if (at) hidden.push(at);
  }
  check('a button or a box reached going up the list is not under the head or the row of its group', hidden.length === 0, hidden);
  await shot('copy_long_list');
  await page.evaluate(() => document.querySelectorAll('#hand-table tr[data-made-up]').forEach((row) => row.remove()));

  // a row entered leaves with its buttons, and the rows left keep theirs; the answer comes in the place of the line under the title, and
  // neither the first tick nor the answer moves the table or a button
  const places = () => page.evaluate(() => ['#hand-table .ia-enter-frame', '#hand-actions > .row > button:nth-last-of-type(2)', '#hand-actions > .row > button:nth-last-of-type(1)']
    .map((one) => document.querySelector(one).getBoundingClientRect()).map((box) => [box.left, box.top].map(Math.round)));
  const above = () => page.evaluate(() => Array.from(document.querySelectorAll('.ia-enter-head[data-view="open"] .ia-state, #hand-note p')).filter((one) => one.offsetParent)
    .map((one) => [Math.round(one.getBoundingClientRect().top), one.innerText.trim()]));
  const before = await places(), [line_] = await above();
  await page.locator('#hand-table .ia-enter-row input').nth(0).check();
  await page.locator('#hand-actions').getByRole('button', { name: 'In Exact invoeren (1)' }).waitFor();
  check('the first tick moves nothing', same(await places(), before), [before, await places()]);
  await page.locator('#hand-actions').getByRole('button', { name: 'In Exact invoeren (1)' }).click();
  await page.waitForFunction(() => document.querySelectorAll('#hand-table .ia-enter-row').length === 2, null, { timeout: 30000 });
  await page.waitForFunction(() => document.querySelector('#hand-note').dataset.said === 'new');
  got = await rows();
  check('two changes left, each with its own buttons', same(got.map((row) => row.buttons.map((one) => one[1])), [['250114', 'KM-1401'], [], ['KM-0801', '12,70']]), got);
  check('the answer stands in the place of the line', same(await above(), [[line_[0], '1 wijziging verwerkt in de werklijst.']]), [line_, await above()]);
  check('and moves nothing', same(await places(), before), [before, await places()]);
  await shot('copy_after_entered');
  await page.locator('#hand-table .ia-enter-row input').nth(0).check();
  await page.waitForFunction(() => document.querySelector('#hand-note').dataset.said === 'old');
  check('the next tick brings the line back', same(await above(), [line_]), [line_, await above()]);
  await page.locator('#hand-table .ia-enter-row input').nth(0).uncheck();

  // narrower windows, to half a screen beside Exact and a zoom of 200 percent: the table and its buttons stay inside its frame
  for (const width of [1280, 1024, 760, 683]) {
    await page.setViewportSize({ width, height: 768 });
    await page.waitForTimeout(300);
    const fit = await page.evaluate(() => {
      const frame = document.querySelector('#hand-table .ia-enter-frame'), edge = frame.getBoundingClientRect();
      const inside = Array.from(frame.querySelectorAll('td, .ia-enter-copy')).filter((one) => one.offsetParent).every((one) => {
        const box = one.getBoundingClientRect();
        return box.left >= edge.left - 1 && box.right <= edge.right + 1;
      });
      return inside && frame.scrollWidth <= frame.clientWidth && document.documentElement.scrollWidth <= window.innerWidth;
    });
    check(`nothing is cut or covered at ${width} px`, fit);
    await shot(`copy_${width}`);
  }
  check('no error in the browser console', errors.length === 0, errors.slice(0, 5));
  await browser.close();
  process.exit(failed ? 1 : 0);
})().catch((error) => { console.error('FAILED', String(error.message).slice(0, 600)); process.exit(1); });
