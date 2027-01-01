// S07: knowledge and AI in the staff area, the free overview for guests, articles for customers.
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
    await button('Lập lá số').press('Enter');
    await button('Mở lá số').press('Enter');
    await page.locator('[data-chart]').waitFor();
    assert.equal(await page.locator('[data-chart] [data-palace]').count(),12);
    await button('Tổng quan').press('Enter');
  }
  async function profile(name) {
    await button('Mở hồ sơ '+name).press('Enter');
    await page.locator('[data-account-detail]').getByRole('heading',{name,exact:true}).waitFor();
    await readings.waitFor();
  }
  async function ask(palace) {
    const form = page.locator('[data-reading-ask]');
    await form.locator('select').selectOption(palace);
    await form.locator('button').press('Enter');
    // The answer appears further down. The keyboard goes with it.
    await focused('#reading-heading');
  }
  const article = state => page.locator(`[data-reading=${state}]`);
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
    await page.locator('[data-overview=ready] [data-overview-gap]').waitFor();
    assert.equal(await page.locator('[data-statement]').count(),0);
    // What the chart itself says is there all the same.
    assert(await page.locator('[data-overview-section=menh] [data-facts]').count()>0);
    await snap('overview-none');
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
    await page.route('**/overview',route => route.abort(),{times:1});
    await guestChart();
    const retry = page.locator('[data-overview-retry]');
    await retry.waitFor();
    assert.equal(await page.locator('[data-chart] [data-palace]').count(),12);
    const reply = page.waitForResponse(r => new URL(r.url()).pathname.endsWith('/overview'));
    await retry.press('Enter');
    await focused('#overview-title');
    const given = await (await reply).json();
    assert.equal(given.knowledge_version,VERSION);
    await page.locator('[data-overview=ready]').waitFor();
    for (const section of given.sections) {
      const shown = page.locator(`[data-overview-section=${section.id}] [data-statement]`);
      assert.deepEqual((await shown.evaluateAll(nodes => nodes.map(node => node.dataset.statement))).sort(),
        section.statements.map(item => item.id).sort());
    }
    // Each statement opens by keyboard onto the facts it rests on and its page in the book.
    for (const item of given.sections[0].statements) {
      const line = page.locator(`[data-overview-section=menh] [data-statement="${item.id}"]`);
      assert.equal(await line.locator('blockquote').innerText(),item.quote);
      await line.locator('summary').press('Enter');
      assert.match(await line.locator('summary').innerText(),new RegExp(`${TITLE}, trang \\d+`));
      for (const fact of item.facts) {
        assert.equal(await line.locator(`[data-fact="${fact.id}"]`).innerText(),fact.text);
      }
      await line.getByText('Chưa ai xác minh').waitFor();
    }
    await page.locator(`[data-overview-book]`).filter({hasText:TITLE}).waitFor();
    await snap('overview');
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
    assert.match(await page.locator('[data-reading-consent]').innerText(),/Tên, email, ngày giờ sinh, mã hồ\s+sơ và các dòng dữ kiện của lá số không được gửi/);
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
        .getByText(own?`Trong ${statements} câu có ${own} câu dựa vào nét riêng`:'chỉ nói điều chung').waitFor();
    }
    await ask('menh');
    await article('queued').getByText('Bài đang chờ tới lượt').waitFor();
    // The statements of the book are there while the model is not.
    assert(await article('queued').locator('[data-statement]').count()>1);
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
      assert(await claim.locator('[data-fact]').count()>0 && await claim.locator('[data-quote]').count()>0);
      assert.match(await claim.locator('[data-quote]').first().innerText(),new RegExp(`${TITLE}, trang \\d+`));
    }
    // What the book says, what the model concludes and what to do stand apart.
    await article('ready').locator('[data-reading-summary]').waitFor();
    assert.equal(await article('ready').locator('[data-insight]').count(),await claims.count());
    await page.locator('[data-reading-turns="12"]').waitFor();
    assert.match(await page.locator('[data-reading-list]').innerText(),/Cung Mệnh[\s\S]*Đã xong/);
    await snap('reading');
    // The book says to weigh this palace with another one, and the page says where.
    await page.locator('[data-reading-list] button').filter({hasText:'Cung Quan Lộc'}).press('Enter');
    await focused('#reading-heading');
    await article('ready').waitFor({timeout:45000});
    await article('ready').locator('summary').filter({hasText:'Mọi câu sách khớp'}).press('Enter');
    const along = article('ready').locator('[data-reading-related=menh]');
    assert.match(await along.innerText(),new RegExp(`Sách dặn xem cùng cung Mệnh[\\s\\S]*${TITLE}, trang \\d+`));
    assert(await along.locator('[data-statement]').count()>0);
    await snap('reading-related');
  } else if (phase === 'reading-failed') {
    await page.reload();
    await page.locator('[data-account-history]').waitFor();
    await profile('Hồ sơ hỏng');
    await ask('menh');
    await article('needs_review').getByText('Bạn không mất lượt.').waitFor({timeout:30000});
    // The wrong article is not shown. What the book says still is.
    assert.equal(await page.locator('[data-claim]').count(),0);
    assert(await article('needs_review').locator('[data-statement]').count()>1);
    await page.locator('[data-reading-turns="12"]').waitFor();
    await snap('reading-failed');
  } else if (phase === 'reading-off') {
    await page.reload();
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
  } else if (phase === 'reading-revoke') {
    await tab('Kho tri thức');
    const source = desk.locator('[data-knowledge-sources] [data-source]');
    await source.locator('summary').press('Enter');
    await change(source.locator('form'),{reason:'Thử thu hồi'});
    await desk.locator('[data-source][data-revoked=true]').waitFor();
    await page.reload();
    await page.locator('[data-account-history]').waitFor();
    await profile('Hồ sơ đọc');
    await button('Tổng quan').press('Enter');
    await page.locator('[data-overview=ready] [data-overview-gap]').waitFor();
    assert.equal(await page.locator('[data-statement]').count(),0);
    await button('Bài luận').press('Enter');
    await page.locator('[data-reading-list] button').filter({hasText:'Cung Mệnh'}).press('Enter');
    await article('ready').locator('[data-reading-withdrawn]').waitFor();
    assert.equal(await page.locator('[data-claim],[data-statement]').count(),0);
    await snap('reading-withdrawn');
    await desk.context().close();
  } else throw new Error('Unexpected phase');
  assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length && !document.cookie));
};
