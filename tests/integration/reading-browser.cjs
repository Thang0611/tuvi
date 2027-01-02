// S07: knowledge and AI in the staff area, the free map for guests, articles for customers.
// Staff work in a window of their own, so nobody has to sign out between the phases.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {totp:code} = require('./admin-browser.cjs');

const PASSWORD = 'Mat-khau-QA-2026', VERSION = 'sach-thu-01', TITLE = 'Sách giả để thử';
let desk;

module.exports = async function reading({page,phase,origin,snap,button,errors,secrets,browser,options}) {
  const focused = selector => page.locator(selector+':focus').waitFor();
  const tab = name => desk.getByRole('button',{name,exact:true}).press('Enter');
  const readings = page.locator('[data-readings]:not([data-readings=loading])');

  async function signIn(view, name) {
    const form = view.locator('[data-account-form="login"]');
    await form.locator('input[name=email]').fill(name+'@example.test');
    await form.locator('input[name=password]').fill(PASSWORD);
    await form.locator('input[name=password]').press('Enter');
  }
  /** The example birth of the form, from the empty page to its chart, by keyboard. */
  async function guestChart() {
    await page.goto(origin);
    await button('Điền ví dụ').press('Enter');
    await button('Kiểm tra ngày giờ sinh').press('Enter');
    await button('Mở lá số').press('Enter');
    await page.locator('[data-chart]').waitFor();
    assert.equal(await page.locator('[data-chart] [data-palace]').count(),12);
  }
  async function profile(name) {
    await button('Mở hồ sơ '+name).press('Enter');
    await page.locator('[data-account-detail]').getByRole('heading',{name,exact:true}).waitFor();
    await readings.waitFor();
  }
  async function ask(palace) {
    const form = page.locator('[data-reading-ask]');
    await form.locator('select').selectOption(palace);
    await form.locator('button[type=submit]').press('Enter');
    // The answer appears further down. The keyboard goes with it.
    await focused('#reading-heading');
  }
  const article = state => page.locator(`[data-reading=${state}]`);
  /** An article names no book and no page. */
  const unnamed = async () => assert.doesNotMatch(await article('ready').innerText(),new RegExp(`trang \\d|${TITLE}`,'i'));
  /** Fills a form of the staff area and sends it with Enter. */
  async function change(form, values, send = 'reason') {
    for (const [name,value] of Object.entries(values)) {
      const field = form.locator(`[name=${name}]`);
      if (typeof value === 'boolean') await field.setChecked(value);
      else if (await field.evaluate(e => e.tagName) === 'SELECT') await field.selectOption(value);
      else await field.fill(value);
    }
    await form.locator(`[name=${send}]`).press('Enter');
  }

  if (phase === 'reading-none') {
    page.on('request', request => {
      const url = decodeURIComponent(request.url());
      if (/2023-01-22|example\.test|Mat-khau|Hồ sơ/.test(url)) errors.push('private URL');
    });
    await guestChart();
    // Without a single book every palace still has something to read, and the facts it was read from.
    await page.locator('[data-map=ready]').waitFor();
    const palaces = page.locator('[data-map-palace]');
    assert.equal(await palaces.count(),12);
    for (let i = 0; i < 12; i++) {
      const palace = palaces.nth(i);
      if (await palace.locator('> button').getAttribute('aria-expanded') === 'false')
        await palace.locator('> button').press('Enter');
      const shown = palace.locator('[data-map-open]');
      await shown.waitFor();
      assert(await shown.locator('[data-map-point]').count()>0);
      const why = shown.locator('[data-map-point] summary').first();
      await why.press('Enter');
      await shown.locator('[data-map-point] [data-fact]').first().waitFor();
    }
    await page.locator('[data-map-palace=tat_ach] > button').press('Enter');
    await page.locator('#map-open-title:focus').waitFor();
    assert.match(await page.locator('[data-map-limits]').innerText(),/không thay cho khám chữa bệnh/);
    assert.doesNotMatch(await page.locator('[data-map]').innerText(),/sách|trang \d/i);
    await snap('map-none');
  } else if (phase === 'reading-publish') {
    const context = await browser.newContext(options);
    desk = await context.newPage();
    desk.setDefaultTimeout(8000);
    desk.on('pageerror', () => errors.push('staff page error'));
    await desk.goto(origin+'/quan-tri');
    await signIn(desk,'boss');
    const input = desk.locator('[data-admin-code] input');
    await input.fill(code(fs.readFileSync(secrets+'/boss_totp','ascii')));
    await input.press('Enter');
    await desk.locator('.admin-tabs').waitFor();
    await tab('Kho tri thức');
    await desk.locator('[data-knowledge-version=""]').waitFor();
    // Every line of the book can be looked at before anyone reads it.
    await desk.getByRole('button',{name:new RegExp('^Xem gói '+TITLE)}).press('Enter');
    const pack = desk.locator('[data-knowledge-pack]');
    await pack.locator('[data-unit]').first().waitFor();
    const all = await pack.locator('[data-unit]').count();
    await pack.locator('select').first().selectOption('quan_loc');
    await desk.waitForFunction(count => {
      const shown = document.querySelectorAll('[data-knowledge-pack] [data-unit]').length;
      return shown > 0 && shown < count;
    },all);
    await change(desk.locator('[data-knowledge-publish] form'),{version:VERSION,reason:'Sách giả, để thử'});
    await desk.locator(`[data-knowledge-version="${VERSION}"]`).waitFor();
    await desk.locator('[data-knowledge-unverified]').waitFor();
    // The form that was used is gone. The keyboard is on the title above it.
    await desk.locator('h2:focus',{hasText:'Tri thức đang phục vụ'}).waitFor();
    // Back to no book at all, and then to the release that was there before.
    for (const version of ['',VERSION]) {
      const back = desk.locator('[data-knowledge-rollback]');
      await back.locator('summary').press('Enter');
      await change(back.locator('form'),{version,reason:'Thử quay lui'});
      await desk.locator(`[data-knowledge-version="${version}"]`).waitFor();
      await desk.locator('h2:focus',{hasText:'Tri thức đang phục vụ'}).waitFor();
    }
    await snap('knowledge',desk);
  } else if (phase === 'reading-overview') {
    // The line drops for this part alone: the chart stays, and trying again is one key.
    await page.route('**/map',route => route.abort(),{times:1});
    await guestChart();
    const retry = page.locator('[data-map-retry]');
    await retry.waitFor();
    assert.equal(await page.locator('[data-chart] [data-palace]').count(),12);
    const reply = page.waitForResponse(r => new URL(r.url()).pathname.endsWith('/map'));
    await retry.press('Enter');
    await focused('#map-title');
    const given = await (await reply).json();
    await page.locator('[data-map=ready]').waitFor();
    assert.equal(await page.locator('[data-map-highlight]').count(),given.highlights.length);
    for (const palace of given.palaces) {
      const row = page.locator(`[data-map-palace=${palace.id}]`);
      const line = row.locator('> button');
      if (await line.getAttribute('aria-expanded') === 'false') await line.press('Enter');
      const shown = row.locator('[data-map-open]');
      await shown.waitFor();
      assert.deepEqual(await shown.locator('[data-map-point]').evaluateAll(nodes => nodes.map(node => node.dataset.mapPoint)),
        palace.points.map(point => point.id));
    }
    await snap('map');
  } else if (phase === 'reading-staff') {
    await tab('AI');
    await desk.locator('[data-ai-state=off]').waitFor();
    const settings = desk.locator('[data-ai-settings]');
    const save = async values => {
      await settings.locator('summary').press('Enter');
      await change(settings.locator('form'),{...values,reason:'Bộ thử S07'});
      await desk.locator('h2:focus',{hasText:'AI viết bài'}).waitFor();
    };
    // Money first, with the door still shut. Both trials then run on made-up charts.
    await save({budget:'10',daily_turns:'20'});
    await desk.locator('[data-ai-state=off]').waitFor();
    const trial = desk.locator('[data-ai-try]');
    // Wrong words are caught by the program, a wrong meaning only by the model that reads again.
    for (const [model,reader,state,problem] of [['gia-lap-sai','gia-lap','needs_review','time'],
      ['gia-lap','gia-lap-soat','needs_review','reread_opposite'],['gia-lap','gia-lap','ready',null]]) {
      await change(trial,{sample:'86',palace:'menh',model,reader},'sample');
      const first = desk.locator('[data-ai-trials] > li').first();
      await first.filter({hasText:model+':'}).filter({hasText:`, ${reader} đọc lại`}).waitFor();
      await desk.locator(`[data-ai-trials] > li:first-child[data-ai-trial=${state}]`).waitFor({timeout:20000});
      if (problem) await first.locator(`[data-ai-problem=${problem}]`).first().waitFor();
      else assert.equal(await first.locator('[data-ai-problem]').count(),0);
    }
    await snap('ai',desk);
    await save({enabled:true});
    await desk.locator('[data-ai-state=on]').waitFor();
  } else if (phase === 'reading-ask') {
    await page.goto(origin+'/ho-so');
    await signIn(page,'guest');
    await page.locator('[data-account-history]').waitFor();
    await profile('Hồ sơ đọc');
    // Nothing is sent to a model before the customer agrees, and the text says what would be.
    assert.match(await page.locator('[data-reading-consent]').innerText(),/Tên, email, ngày giờ sinh và mã hồ sơ không được gửi/);
    assert.equal(await page.locator('[data-reading-ask]').count(),0);
    await snap('reading-consent');
    const board = page.waitForResponse(r => r.request().method() === 'GET' && r.url().endsWith('/readings'));
    await page.locator('[data-reading-consent] button').press('Enter');
    await focused('#reading-title');
    await page.locator('[data-account-consent=ai_processing]:checked').waitFor({state:'attached'});
    assert.equal(await page.locator('[data-reading-turns]').getAttribute('data-reading-turns'),'20');
    // What a turn buys is said before it is spent, also how much of it is about this person alone.
    const {palaces} = await (await board).json();
    for (const {id,statements,own} of palaces.filter(item => item.enough)) {
      await page.locator('[data-reading-ask] select').selectOption(id);
      await page.locator('#reading-own[role=status]')
        .getByText(own?`Trong ${statements} căn cứ có ${own} điều riêng của bạn`:'chỉ nói điều chung').waitFor();
    }
    await ask('menh');
    await article('queued').getByText('Bài đang chờ tới lượt').waitFor();
    // What stands in the chart is there while the model is not.
    assert(await article('queued').locator('.overview-facts li').count()>1);
    await snap('reading-waiting');
  } else if (phase === 'reading-held') {
    await article('running').getByText('Mô hình đang viết').waitFor({timeout:20000});
  } else if (phase === 'reading-lost') {
    // What was there stays, and the page says that it goes on asking.
    await article('running').getByText('Máy chủ chưa trả lời được, máy đang thử lại.').waitFor({timeout:20000});
  } else if (phase === 'reading-article') {
    // Nobody pressed anything: the page asked again by itself.
    await article('ready').waitFor({timeout:45000});
    const claims = article('ready').locator('[data-claim]');
    assert(await claims.count()>0);
    await article('ready').getByText('Bài do mô hình giả lập viết để thử.').waitFor();
    for (const claim of await claims.all()) {
      await claim.locator('summary').press('Enter');
      assert(await claim.locator('[data-fact]').count()>0);
    }
    await article('ready').locator('[data-reading-summary]').waitFor();
    // The reasons are in the chart. Which book they were learnt from stays with the staff.
    await unnamed();
    await page.locator('[data-reading-turns="12"]').waitFor();
    assert.match(await page.locator('[data-reading-list]').innerText(),/Cung Mệnh[\s\S]*Đã xong/);
    await snap('reading');
    await page.locator('[data-reading-list] button').filter({hasText:'Cung Quan Lộc'}).press('Enter');
    await focused('#reading-heading');
    await article('ready').waitFor({timeout:45000});
    await article('ready').locator('[data-claim]').first().waitFor();
    await unnamed();
  } else if (phase === 'reading-failed') {
    // Loading the page again keeps somebody at what they were reading.
    await page.reload();
    await article('ready').locator('#reading-heading').filter({hasText:'Cung Quan Lộc'}).waitFor();
    await page.goto(origin+'/ho-so');
    await page.locator('[data-account-history]').waitFor();
    await profile('Hồ sơ hỏng');
    await ask('menh');
    await article('needs_review').getByText('Bạn không mất lượt.').waitFor({timeout:30000});
    // The wrong article is not shown. The chart and the way to the map still are.
    assert.equal(await page.locator('[data-claim],[data-essay-part]').count(),0);
    assert(await article('needs_review').locator('.overview-facts li').count()>1);
    await article('needs_review').getByRole('button',{name:'Mở Bản đồ'}).waitFor();
    await page.locator('[data-reading-turns="12"]').waitFor();
    await snap('reading-failed');
  } else if (phase === 'reading-off') {
    await page.goto(origin+'/ho-so');
    await page.locator('[data-account-history]').waitFor();
    await profile('Hồ sơ đọc');
    await page.locator('[data-reading-closed]').filter({hasText:'tạm tắt'}).waitFor();
    assert.equal(await page.locator('[data-reading-ask]').count(),0);
    await page.locator('[data-reading-list] button').filter({hasText:'Cung Mệnh'}).press('Enter');
    await article('ready').locator('[data-claim]').first().waitFor();
  } else if (phase === 'reading-consent') {
    const box = '[data-account-consent=ai_processing]';
    await page.locator('[data-account-rights] summary').press('Enter');
    await page.locator(box).press('Space');
    await page.locator('[data-reading-consent]').waitFor();
    assert.equal(await page.locator('[data-reading],[data-reading-list]').count(),0);
    await focused(box);
    await page.locator(box).press('Space');
    await page.locator('[data-reading-list]').waitFor();
    await focused(box);
  } else if (phase === 'reading-essay') {
    // The palace no book speaks about to a customer has an essay made from the points of this program.
    await page.goto(origin+'/ho-so');
    await page.locator('[data-account-history]').waitFor();
    await profile('Hồ sơ đọc');
    await ask('tat_ach');
    const essay = article('ready');
    await essay.waitFor({timeout:45000});
    const parts = essay.locator('[data-essay-part]');
    assert(await parts.count()>1);
    for (const part of await parts.all()) {
      await part.locator('summary').press('Enter');
      assert(await part.locator('[data-fact]').count()>0);
    }
    await essay.locator('[data-reading-summary]').waitFor();
    await essay.locator('[data-essay-limits]').getByText('không thay cho khám chữa bệnh').waitFor();
    assert.doesNotMatch(await essay.innerText(),/sách/i);
    await snap('reading-essay');
  } else if (phase === 'reading-guest') {
    // On a telephone, from a palace of a chart nobody has saved, over signing in and saving, to the article of that palace.
    const search = () => new URL(page.url()).search;
    await button('Đăng xuất').press('Enter');
    await page.locator('[data-account-form=login]').waitFor();
    // Whoever takes this telephone next starts at their own list.
    assert.equal(search(),'');
    // snap leaves a wide window behind.
    const small = () => page.setViewportSize({width:390,height:844});
    await small();
    await guestChart();
    await page.locator('[data-tab=chart]').click();
    await page.locator('[data-chart-view=fit] [data-palace=tat_ach]').click();
    await page.locator('[data-read-palace]').click();
    await focused('#map-open-title');
    await page.locator('[data-map-open=tat_ach] [data-map-article]').click();
    await focused('#teaser-title');
    assert.match(await page.locator('#teaser-title').innerText(),/Cung Tật Ách/);
    await button('Lưu lá số để đọc bài luận').click();
    await signIn(page,'guest');
    await page.locator('[data-account-claim] input[name=name]').fill('Hồ sơ từ khách');
    await page.locator('[data-account-claim] button[type=submit]').click();
    await page.locator('[data-claim-next]').filter({hasText:'Đọc tiếp Cung Tật Ách'}).click();
    const step = page.locator('[data-reading-step=write]');
    await step.locator('#reading-heading:focus').filter({hasText:'Cung Tật Ách'}).waitFor();
    assert.match(search(),/^\?ho-so=[0-9a-f-]{36}&phan=tat_ach$/);
    await snap('reading-step-small');
    await small();
    await page.locator('[data-reading-write=tat_ach]').click();
    const essay = article('ready');
    const same = () => essay.locator('#reading-heading:focus').filter({hasText:'Cung Tật Ách'}).waitFor({timeout:45000});
    await same();
    // The article comes first and its words are in sight. What stands in the chart waits behind a line below them.
    const seen = await essay.evaluate(view => {
      const top = one => view.querySelector(one).getBoundingClientRect().top;
      return {title:top('#reading-heading'),words:top('[data-essay-part] p'),facts:top('.overview-facts'),
        open:view.querySelector('.overview-facts').open,wide:document.documentElement.scrollWidth-innerWidth};
    });
    assert(seen.title >= 0 && seen.title < 60 && seen.words < 844 && seen.facts > seen.words && !seen.open && seen.wide <= 0,JSON.stringify(seen));
    await snap('reading-small');
    await small();
    // Nobody is told about illness, so nobody is invited to ask about this palace.
    assert.equal(await page.locator('[data-reading-chat]').count(),0);
    await page.locator('[data-reading-after=tai_bach]').click();
    await step.locator('#reading-heading:focus').filter({hasText:'Cung Tài Bạch'}).waitFor();
    assert.match(search(),/phan=tai_bach$/);
    await page.locator('[data-reading-before=tat_ach]').click();
    await same();
    // The board knows that the article is there, and leads straight to it.
    await page.locator('[data-tab=chart]').click();
    await page.locator('[data-chart-view=fit] [data-palace=tat_ach]').click();
    await page.locator('[data-read-article]').click();
    await same();
    // A session that ran out meanwhile costs the place on the page nothing.
    await page.context().clearCookies();
    await page.locator('[data-reading-list] button').first().click();
    await signIn(page,'guest');
    await same();
    // Another chart starts without what was open in this one.
    await button('Về danh sách lá số').click();
    assert.equal(search(),'');
    await profile('Hồ sơ đọc');
    assert.equal(await page.locator('[data-reading],[data-reading-step]').count(),0);
    assert.equal(search(),'');
    await page.setViewportSize({width:1440,height:960});
  } else if (phase === 'reading-revoke') {
    await tab('Kho tri thức');
    const source = desk.locator('[data-knowledge-sources] [data-source]');
    await source.locator('summary').press('Enter');
    await change(source.locator('form'),{reason:'Thử thu hồi'});
    await desk.locator('[data-source][data-revoked=true]').waitFor();
    await page.goto(origin+'/ho-so');
    await page.locator('[data-account-history]').waitFor();
    await profile('Hồ sơ đọc');
    await button('Bản đồ').press('Enter');
    await page.locator('[data-map=ready]').waitFor();
    await button('Bài luận').press('Enter');
    await page.locator('[data-reading-list] button').filter({hasText:'Cung Mệnh'}).press('Enter');
    await article('ready').locator('[data-reading-withdrawn]').waitFor();
    assert.equal(await page.locator('[data-claim]').count(),0);
    await snap('reading-withdrawn');
    await desk.context().close();
  } else throw new Error('Unexpected phase');
  assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length && !document.cookie));
};
