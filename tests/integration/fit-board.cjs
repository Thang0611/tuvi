// The board of a telephone: twelve palaces in the width there is, each of them opening its own facts.
const assert = require('node:assert/strict');

// Where a palace stands follows from its branch alone. Written down here and not taken from the page's code.
const ROWS = [['Tỵ','Ngọ','Mùi','Thân'],['Thìn',null,null,'Dậu'],['Mão',null,null,'Tuất'],['Dần','Sửu','Tý','Hợi']];

module.exports = async ({page,reader,facts,snap}) => {
  const cell = id => reader.locator(`[data-chart-view=fit] [data-palace="${id}"]`);
  const sheet = page.locator('dialog[open]');
  const focused = id => reader.locator(`[data-palace="${id}"]:focus`).waitFor();
  const measure = () => page.evaluate(() => {
    const box = document.querySelector('.chart-viewport'), frame = box.getBoundingClientRect();
    return {wide:box.scrollWidth - box.clientWidth, height:frame.height,
      page:document.documentElement.scrollWidth - innerWidth,
      cells:[...box.querySelectorAll('[data-palace]')].map(one => {
        const at = one.getBoundingClientRect();
        return {id:one.dataset.palace,width:at.width,height:at.height,inside:at.left >= frame.left && at.right <= frame.right + 1,
          column:Math.floor((at.left + at.width/2 - frame.left)/(frame.width/4)),
          row:Math.floor((at.top + at.height/2 - frame.top)/(frame.height/4)),
          cut:one.scrollWidth > one.clientWidth + 1};
      })};
  });
  for (const width of [360,390,430]) {
    await page.setViewportSize({width,height:844});
    await reader.locator('[data-view=fit]').click();
    await reader.locator('[data-chart-view=fit]').waitFor();
    const seen = await measure();
    assert(seen.wide <= 1 && seen.page <= 0,`${width}: ${seen.wide} ${seen.page}`);
    assert(seen.height >= 280 && seen.height <= 420,`${width}: cao ${seen.height}`);
    assert.deepEqual(seen.cells.map(one => one.id).sort(),facts.palaces.map(p => p.id).sort());
    for (const one of seen.cells) {
      const palace = facts.palaces.find(p => p.id === one.id);
      assert.equal(ROWS[one.row]?.[one.column],palace.branch,`${width}: ${one.id}`);
      assert(one.inside && !one.cut && one.width >= 44 && one.height >= 44,`${width}: ${JSON.stringify(one)}`);
    }
  }
  await page.setViewportSize({width:390,height:844});
  for (const palace of facts.palaces) {
    const shown = await cell(palace.id).innerText();
    const major = palace.stars.filter(star => star.kind === 'major').map(star => star.name);
    assert(shown.includes(palace.name) && shown.includes(palace.branch),palace.id);
    for (const name of major.slice(0,2)) assert(shown.includes(name),name);
    assert.equal(shown.includes('Vô chính diệu'),!major.length);
    await cell(palace.id).click();
    await sheet.locator('#detail-title:focus').waitFor();
    const open = await sheet.innerText();
    assert(open.includes(`${palace.name} · ${palace.stem} ${palace.branch}`));
    for (const star of palace.stars) assert(open.includes(star.name),star.name);
    assert(await sheet.locator('[data-read-palace]').evaluate(e => e.getBoundingClientRect().bottom <= innerHeight));
    // Three ways out, and each leads back to the palace that was pressed.
    if (palace.id === 'menh') await sheet.locator('[data-close-detail]').click();
    else if (palace.id === 'phu_the') await page.mouse.click(190,20);
    else await page.keyboard.press('Escape');
    await sheet.waitFor({state:'detached'});
    await focused(palace.id);
  }
  // Another palace pressed before the browser has said that the last tray is closed.
  await cell('menh').click();
  await sheet.waitFor();
  await page.evaluate(() => {
    document.querySelector('dialog[open]').close();
    document.querySelector('[data-chart-view=fit] [data-palace=phuc_duc]').click();
  });
  await sheet.locator('#detail-title:focus').filter({hasText:'Phúc Đức'}).waitFor();
  await page.waitForTimeout(100);
  assert.equal(await sheet.count(),1);
  await page.keyboard.press('Escape');
  await focused('phuc_duc');
  await page.locator('dialog').waitFor({state:'detached'});
  // From a palace to what it means, and back to the whole board.
  await cell('tat_ach').press('Enter');
  await sheet.locator('[data-read-palace]').press('Enter');
  await reader.locator('[data-map-open=tat_ach] #map-open-title:focus').waitFor();
  assert.equal(await page.locator('dialog').count(),0);
  await reader.locator('[data-map-back]').press('Enter');
  await focused('tat_ach');
  await reader.locator('[data-chart-info]').press('Enter');
  const info = await sheet.innerText();
  for (const value of [facts.heaven.can_chi,facts.heaven.nap_am,facts.heaven.cuc,...Object.values(facts.birth.pillars)])
    assert(info.includes(value),value);
  await page.keyboard.press('Escape');
  await reader.locator('[data-chart-info]:focus').waitFor();
  // The parts without a tab of their own are one tap below the four.
  assert.equal(await reader.locator('.chart-tabs button:visible').count(),4);
  await reader.locator('[data-tab=map]').click();
  assert.deepEqual(await reader.locator('.chart-parts button:visible').allInnerTexts(),['12 cung','Năm xem','Bát Tự']);
  await reader.locator('[data-part=year]').click();
  await page.locator('#year-title').waitFor();
  assert.equal(await reader.locator('[data-tab=map]').getAttribute('data-holds'),'');
  await reader.locator('[data-part=map]').click();
  await reader.locator('[data-map-board]').click();
  // Turned on its side the telephone keeps the board it had.
  await page.setViewportSize({width:844,height:390});
  await reader.locator('[data-view=fit][aria-pressed=true]').waitFor();
  assert((await measure()).wide <= 1);
  await snap('chart-fit');
};
