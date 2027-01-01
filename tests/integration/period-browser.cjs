const assert = require('node:assert/strict');
const {readFile} = require('node:fs/promises');

module.exports = async ({page, snap, button, response, facts}) => {
  const periods = response.url() + '/periods?year=';
  const year = page.locator('[data-period-year]');
  const board = page.locator('[data-chart-view]');
  // It stands in a part of the page that is out of sight while a year is chosen.
  const download = page.getByRole('button',{name:'Tải PNG',exact:true,includeHidden:true});
  const preview = page.locator('[data-export-image]');
  // The export stands in another part of the page. What it prints follows the year chosen here.
  await button('Thêm').press('Enter');
  await button('Xem trước bản xuất').press('Enter');
  await preview.waitFor();
  await button('Lá số').press('Enter');
  async function select(next) {
    const pending = page.waitForResponse(periods + next);
    await year.selectOption(String(next));
    const reply = await pending;
    assert.equal(reply.status(), 200);
    assert.equal(reply.headers()['cache-control'], 'no-store');
    await board.getByText(new RegExp('^Năm ' + next + ' ·')).waitFor();
    const data = await reply.json();
    assert.equal(data.chart_version_id, facts.chart_version_id);
    for (const palace of facts.palaces) {
      const transit = data.stars.filter(star => star.palace_id === palace.id);
      const expected = [...palace.stars, ...transit];
      const cell = board.locator('[data-palace="' + palace.id + '"]');
      const printed = preview.locator('[data-export-palace="' + palace.id + '"]');
      // The grid groups stars by kind, so compare names without relying on their order.
      assert.deepEqual(
        (await cell.locator('[data-star]').evaluateAll(nodes=>nodes.map(el=>el.dataset.star))).sort(),
        expected.map(star => star.name).sort());
      assert.deepEqual(
        await cell.locator('[data-kind="transit"] [data-star]').evaluateAll(nodes=>nodes.map(el=>el.dataset.star)),
        transit.map(star => star.name));
      const printedText = await printed.textContent();
      for (const star of expected) assert(printedText.includes(star.name), star.name);
      for (const star of transit) assert(printedText.includes('Lưu tinh: ' + star.name));
      for (const item of data.hoa.filter(item => item.palace_id === palace.id))
        assert(printedText.includes(`Lưu Hóa ${item.type}: ${item.star}`));
    }
  }
  for (const next of [2028,2026,2027,2026,2028,2027,2028,2026,2027,2028]) await select(next);
  let resume, entered, done;
  const pause = new Promise(resolve => { resume = resolve; });
  const started = new Promise(resolve => { entered = resolve; });
  const finished = new Promise(resolve => { done = resolve; });
  await page.route(periods + '2026', async route => {
    try {
      const result = await route.fetch();
      entered();
      await pause;
      await route.fulfill({response:result}).catch(()=>{});
    } finally { done(); }
  }, {times:1});
  await year.selectOption('2026');
  await started;
  try {
    assert(await download.isDisabled());
    await board.getByText(/^Năm 2028 ·/).waitFor();
    await select(2027);
  } finally { resume(); }
  await finished;
  await board.getByText(/^Năm 2027 ·/).waitFor();
  await page.route(periods + '2028', route => route.abort(), {times:1});
  await year.selectOption('2028');
  const retry = page.locator('[data-period-retry]');
  await retry.waitFor();
  assert(await download.isDisabled());
  await board.getByText(/^Năm 2027 ·/).waitFor();
  await retry.press('Enter');
  await board.getByText(/^Năm 2028 ·/).waitFor();

  const transit = page.locator('[data-period-layer="transit"]');
  await transit.uncheck();
  assert.equal(await board.locator('[data-kind="transit"]').count(), 0);
  assert(!(await preview.textContent()).includes('Lưu tinh:'));
  await transit.check();
  assert((await preview.textContent()).includes('Lưu tinh:'));
  for (const layer of ['major','minor']) {
    const toggle = page.locator(`[data-period-layer="${layer}"]`);
    await toggle.uncheck();
    await toggle.check();
  }
  await button('Thêm').press('Enter');
  // Entered birth data, the four pillars and the age identify a person: hidden unless asked for.
  const hidden = ['qa-export-private', '22/01/2023', '01:00', 'Tuổi năm xem', facts.birth.pillars.day,
    facts.chart_version_id];
  for (const field of hidden) assert(!(await preview.textContent()).includes(field));
  await page.getByLabel('Hiện biệt danh').check();
  assert((await preview.textContent()).includes(hidden[0]));
  await page.getByLabel('Hiện biệt danh').uncheck();
  const birthToggle = page.getByLabel('Hiện ngày giờ sinh, tứ trụ và tuổi');
  await birthToggle.check();
  for (const field of hidden.slice(1, 5)) assert((await preview.textContent()).includes(field), field);
  await birthToggle.uncheck();
  async function pngBytes() {
    const event = page.waitForEvent('download');
    await download.press('Enter');
    const png = await event;
    assert.equal(png.suggestedFilename(), 'tu-vi-la-so.png');
    const bytes = await readFile(await png.path());
    assert.equal(bytes.subarray(1,4).toString(), 'PNG');
    const types = [];
    for (let offset = 8; offset < bytes.length;) {
      types.push(bytes.toString('ascii', offset + 4, offset + 8));
      offset += 12 + bytes.readUInt32BE(offset);
    }
    assert(!types.some(type => ['tEXt','zTXt','iTXt','eXIf'].includes(type)));
    for (const field of hidden) assert(!bytes.includes(field));
    return bytes;
  }
  assert.equal(await preview.locator('rect').first().getAttribute('fill'), '#faf8f3');
  const color = await pngBytes();
  await page.getByLabel('Kiểu ảnh').selectOption('mono');
  assert.equal(await preview.locator('rect').first().getAttribute('fill'), '#ffffff');
  assert(!color.equals(await pngBytes()));

  await page.evaluate(() => {
    Object.defineProperty(navigator, 'clipboard', {configurable:true, value:{
      writeText:async (value) => { window.testClipboard = value; }
    }});
  });
  await button('Sao chép bản chữ').press('Enter');
  await page.getByText('Đã sao chép bản chữ.', {exact:true}).waitFor();
  const copied = await page.evaluate(() => window.testClipboard);
  await page.evaluate(() => {
    Object.defineProperty(navigator, 'clipboard', {configurable:true, value:{
      writeText:async () => { throw new DOMException('Denied', 'NotAllowedError'); }
    }});
  });
  await button('Sao chép bản chữ').press('Enter');
  const fallback = page.getByLabel('Bản chữ để sao chép');
  await fallback.waitFor();
  const plain = await fallback.inputValue();
  assert.equal(plain, copied);
  for (const field of hidden) assert(!plain.includes(field));
  assert.match(plain, /Lá số tử vi · Năm 2028/);
  assert.match(plain, /chưa được chuyên gia đối chứng/);
  assert.match(plain, /Tài Bạch/);
  await snap('period-export');
};
