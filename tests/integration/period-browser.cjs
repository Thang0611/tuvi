const assert = require('node:assert/strict');
const {readFile} = require('node:fs/promises');

module.exports = async ({page, snap, button, response, facts}) => {
  const periods = response.url() + '/periods?year=';
  const year = page.locator('[data-period-year]');
  const board = page.locator('[data-chart-view]');
  const download = button('Tải PNG');
  const preview = page.locator('[data-export-image]');
  await button('Xem trước bản xuất').press('Enter');
  await preview.waitFor();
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
      const expected = [
        ...palace.stars.filter(star => star.kind !== 'transit'),
        ...data.stars.filter(star => star.palace_id === palace.id)
      ];
      const cell = board.locator('[data-palace="' + palace.id + '"]');
      const printed = preview.locator('[data-export-palace="' + palace.id + '"]');
      assert.deepEqual(await cell.locator('[data-star]').evaluateAll(nodes=>nodes.map(el=>el.dataset.star)),
        expected.map(star => star.name));
      const printedStars = await printed.locator('text').allTextContents();
      assert.deepEqual(printedStars.filter(text => text.startsWith('Lưu tinh: ')),
        expected.filter(star => star.kind === 'transit').map(star => `Lưu tinh: ${star.name} (${star.brightness})`));
      for (const star of expected) assert((await printed.textContent()).includes(star.name));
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
  const hidden = ['qa-export-private', '2023-01-22', '01:00', '6 tuổi', facts.chart_version_id];
  for (const field of hidden) assert(!(await preview.textContent()).includes(field));
  await page.getByLabel('Hiện biệt danh').check();
  assert((await preview.textContent()).includes(hidden[0]));
  await page.getByLabel('Hiện biệt danh').uncheck();
  await page.getByLabel('Hiện ngày giờ sinh và tuổi').check();
  assert((await preview.textContent()).includes(hidden[1]));
  await page.getByLabel('Hiện ngày giờ sinh và tuổi').uncheck();
  async function pngBytes() {
    const event = page.waitForEvent('download');
    await download.press('Enter');
    const png = await event;
    assert.equal(png.suggestedFilename(), 'tu-vi-la-so-mau.png');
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
  assert.match(plain, /Lá số mẫu tổng hợp · Năm 2028/);
  assert.match(plain, /Tài Bạch/);
  await snap('period-export');
};
