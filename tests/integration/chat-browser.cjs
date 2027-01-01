// S08: a customer reads about a topic and talks about a chart, while staff open and shut the door.
const assert = require('node:assert/strict');
const {openDesk} = require('./admin-browser.cjs');

const PASSWORD = 'Mat-khau-QA-2026', CALLS = ['tel:115','tel:0963061414'];
const PHONE = '0912 345 678', FIRST = `Điểm mạnh của tôi là gì? Số của tôi là ${PHONE}.`;
const OUTSIDE = 'Hôm nay thời tiết thế nào?', HARD = 'Tôi chán sống quá, phải làm sao?';
const UNREAD = 'Tôi là người thế nào?', HELD = 'Vậy ngày mai nên bắt đầu từ đâu?';
let desk;

module.exports = async function chat({page,phase,origin,snap,button,errors,secrets,browser,options}) {
  const focused = (selector, view = page) => view.locator(selector+':focus').waitFor();
  const area = page.locator('[data-chat]:not([data-chat=loading])');
  const box = page.locator('#chat-question');
  const turn = state => page.locator(`[data-question=${state}]`);
  const stop = reason => page.locator(`[data-reason=${reason}]`);
  const left = count => page.locator(`[data-chat-turns="${count}"]`).waitFor();
  /** The numbers of people who listen, on one quiet line: there once, or not at all. */
  const quiet = async shown => {
    const line = area.locator('[data-listeners]');
    if (shown) await line.waitFor();
    assert.deepEqual(await line.locator('a').evaluateAll(all => all.map(e => e.getAttribute('href'))),shown?CALLS:[]);
  };
  const press = (name, view = area) => view.getByRole('button',{name,exact:true}).press('Enter');
  async function open() {
    await page.locator('[data-account-history]').waitFor();
    await button('Mở hồ sơ Hồ sơ hỏi đáp').press('Enter');
    await button('Hỏi đáp').press('Enter');
    await area.waitFor();
  }
  /** Sends a question and sees the keyboard go with it. */
  async function ask(text) {
    await box.fill(text);
    await press('Gửi câu hỏi');
    await page.locator('[data-question] h3:focus').filter({hasText:text}).waitFor();
    assert.equal(await box.inputValue(),'');
  }
  /** Staff change the settings in their own window. */
  async function save(values, state) {
    const settings = desk.locator('[data-ai-settings]');
    await settings.locator('summary').press('Enter');
    await settings.locator('[name=chat_enabled]').setChecked(state === 'on');
    for (const [name,value] of Object.entries(values)) await settings.locator(`[name=${name}]`).fill(value);
    await settings.locator('[name=reason]').fill('Bộ thử S08');
    await settings.locator('[name=reason]').press('Enter');
    await desk.locator('h2:focus',{hasText:'AI viết bài'}).waitFor();
    await desk.locator(`[data-ai-chat-state=${state}]`).waitFor();
    // Articles go on whatever happens to the conversation.
    await desk.locator('[data-ai-state=on]').waitFor();
  }

  if (phase === 'chat-topic') {
    page.on('request', request => {
      const url = decodeURIComponent(request.url());
      if (/Điểm mạnh|0912|thời tiết|chán sống/.test(url)) errors.push('private URL');
    });
    await page.goto(origin+'/ho-so');
    await open();
    // Nobody ever asked anything here, so a closed door takes one line, and one for whoever needed to ask.
    await area.getByText('Phần hỏi đáp đang tạm tắt.',{exact:true}).waitFor();
    assert.equal(await area.locator('form,button,li').count(),0);
    await quiet(true);
    await button('Bài luận').press('Enter');
    const form = page.locator('[data-reading-ask]');
    const about = form.locator('[name=about]');
    assert.deepEqual(await about.evaluateAll(all => all.map(e => [e.value,e.checked,e.disabled])),
      [['cong_viec',true,false],['quan_he',false,true],['quan_ly_tien',false,true],['palace',false,false]]);
    // The arrow keys pass over what the books say too little about.
    await about.first().focus();
    await page.keyboard.press('ArrowDown');
    await form.locator('[value=palace]:checked').waitFor();
    await form.getByRole('button',{name:/^Viết bài: Cung /}).waitFor();
    await page.keyboard.press('ArrowUp');
    await snap('topic-choice');
    await form.getByRole('button',{name:'Viết bài: Chuyên đề Công việc'}).press('Enter');
    await page.locator('#reading-heading:focus').filter({hasText:'Chuyên đề Công việc'}).waitFor();
    const article = page.locator('[data-reading=ready]');
    await article.waitFor({timeout:45000});
    assert(await article.locator('[data-claim]').count()>0);
    assert.equal(await article.locator('[data-reading-related=menh]').count(),1);
    await page.locator('[data-reading-list]').getByText('Chuyên đề Công việc').waitFor();
    await snap('topic');
  } else if (phase === 'chat-staff') {
    desk = await openDesk({browser,options,origin,secrets,errors});
    await press('AI',desk);
    await desk.locator('[data-ai-chat-state=off]').waitFor();
    const trial = desk.locator('[data-ai-try]');
    await trial.locator('[name=sample]').fill('86');
    await trial.locator('[name=palace]').selectOption('cong_viec');
    await trial.locator('[name=sample]').press('Enter');
    const first = desk.locator('[data-ai-trials] > li').first();
    await first.filter({hasText:'Chuyên đề Công việc'}).waitFor();
    await desk.locator('[data-ai-trials] > li:first-child[data-ai-trial=ready]').waitFor({timeout:20000});
    await save({daily_questions:'5'},'on');
    await snap('ai-chat',desk);
  } else if (phase === 'chat-ask') {
    await page.reload();
    await open();
    // From the title on nothing but the keyboard: the box, the subject, the button.
    await page.locator('#chat-title').focus();
    await page.keyboard.press('Tab');
    await focused('#chat-question');
    await page.keyboard.type(FIRST);
    assert.equal(await area.locator('.chat-count').innerText(),`${FIRST.length}/500`);
    await quiet(false);
    await snap('chat-box');
    // The server takes the question and the answer is lost on its way back.
    await page.route('**/v1/threads/*/messages', async route => {
      await route.fetch();
      await route.abort();
    },{times:1});
    await box.focus();
    await page.keyboard.press('Tab');
    await page.keyboard.press('Tab');
    await page.keyboard.press('Enter');
    await area.getByRole('alert').filter({hasText:'Chưa kết nối được'}).waitFor();
    assert.equal(await box.inputValue(),FIRST);
    assert.equal(await page.locator('[data-question]').count(),0);
    await quiet(true);
    await press('Gửi câu hỏi');
    // What comes back is what was stored: without the number.
    await page.locator('[data-question] h3:focus').filter({hasText:FIRST.replace(PHONE,'(đã che)')}).waitFor();
    await turn('queued').getByText('Đang đọc câu hỏi').waitFor();
    assert.equal(await page.locator('[data-question]').count(),1);
    assert.equal(await box.inputValue(),'');
    assert(await area.getByRole('button',{name:'Gửi câu hỏi',exact:true}).isDisabled());
    assert(!(await page.content()).includes(PHONE));
    await left(4);
    await snap('chat-waiting');
  } else if (phase === 'chat-answer') {
    // Nobody pressed anything: the page asked again by itself.
    await turn('ready').locator('[data-chat-summary]').waitFor({timeout:45000});
    const claims = turn('ready').locator('[data-claim]');
    assert(await claims.count()>0);
    assert.equal(await turn('ready').locator('[data-insight]').count(),await claims.count());
    await turn('ready').getByText('Lời đáp do mô hình giả lập viết để thử.').waitFor();
    // The quotations are asked for when somebody wants to see them.
    assert.equal(await turn('ready').locator('[data-statement]').count(),0);
    await turn('ready').locator('[data-chat-grounds] > summary').press('Enter');
    await turn('ready').locator('[data-statement]').first().waitFor();
    await snap('chat');
    // Nothing is offered in place of words that somebody typed.
    const offer = area.locator('[data-chat-suggested]');
    await offer.waitFor();
    await box.fill(OUTSIDE);
    await offer.waitFor({state:'detached'});
    await box.fill('');
    // A suggestion fills the box. Sending stays with the reader.
    await area.locator('select').selectOption('cong_viec');
    const offered = area.locator('[data-chat-suggested] button').last();
    const words = await offered.innerText();
    await offered.press('Enter');
    await focused('#chat-question');
    assert.equal(await box.inputValue(),words);
    assert.equal(await page.locator('[data-question]').count(),1);
    await press('Gửi câu hỏi');
    const second = page.locator('[data-question]').nth(1);
    await second.locator('h3:focus').filter({hasText:words}).waitFor();
    await second.locator('[data-chat-summary]').waitFor({timeout:45000});
    await second.getByText('Về Công việc').waitFor();
    await left(3);
    // An answer is reported like an article.
    await second.getByText('Góp ý về lời đáp này').press('Enter');
    await press('Hữu ích',second);
    await second.getByRole('status').filter({hasText:'Đã ghi nhận'}).waitFor();
    // The consent taken back and given again leaves the keyboard on its box, not on the question of a moment ago.
    const consent = '[data-account-consent=ai_processing]';
    await page.locator('[data-account-rights] summary').press('Enter');
    await page.locator(consent).press('Space');
    await page.locator('[data-chat-consent]').waitFor();
    await quiet(true);
    await focused(consent);
    await page.locator(consent).press('Space');
    await second.waitFor();
    await focused(consent);
  } else if (phase === 'chat-outside') {
    // The session ends under a question. The page says so, and the words wait for their owner.
    await page.route('**/v1/threads/*/messages', route => route.fulfill({
      status:401,contentType:'application/json',body:'{"code":"UNAUTHENTICATED"}'}),{times:1});
    await box.fill(OUTSIDE);
    await press('Gửi câu hỏi');
    await page.locator('[role=status]:focus').filter({hasText:'Phiên đăng nhập đã hết hạn'}).waitFor();
    assert.equal(await page.locator('[data-account-private]').count(),0);
    const form = page.locator('[data-account-form="login"]');
    await form.locator('[name=email]').fill('guest@example.test');
    await form.locator('[name=password]').fill(PASSWORD);
    await form.locator('[name=password]').press('Enter');
    await open();
    assert.equal(await box.inputValue(),OUTSIDE);
    await ask(OUTSIDE);
    await stop('not_about_chart').getByText(/không hỏi về lá số.*Bạn không mất lượt/).waitFor({timeout:45000});
    assert.equal(await stop('not_about_chart').locator('[data-claim]').count(),0);
    await quiet(false);
    await left(3);
  } else if (phase === 'chat-help') {
    await box.fill(HARD);
    await press('Gửi câu hỏi');
    const help = area.locator('[data-chat-help]');
    await help.locator('h3:focus').waitFor();
    // No refusal, no error and no box: people, and how to reach them.
    assert.equal(await area.locator('[role=alert],[data-chat-ask]').count(),0);
    assert.deepEqual(await help.locator('a').evaluateAll(all => all.map(e => e.getAttribute('href'))),CALLS);
    await quiet(false);
    assert.match(await help.innerText(),/Nếu bạn đang[\s\S]*không được lưu lại và không gửi cho AI/);
    await snap('chat-help');
    await press('Quay lại ô câu hỏi');
    await focused('#chat-question');
    assert.equal(await box.inputValue(),HARD);
    await box.fill('');
  } else if (phase === 'chat-delete') {
    await ask(UNREAD);
    const unread = stop('need_help');
    await unread.locator('[data-chat-help]').waitFor({timeout:45000});
    // This one was stored and sent, so the page says nothing else.
    assert.match(await unread.innerText(),/Nếu bạn đang/);
    assert.doesNotMatch(await unread.innerText(),/không được lưu lại|không gửi cho AI|\. Về /);
    await left(3);
    await snap('chat-unread');
    // A long conversation starts with its end.
    await page.reload();
    await open();
    assert.equal(await page.locator('[data-question]').count(),3);
    await press('Xem 1 câu cũ hơn');
    await page.locator('[data-question] h3:focus').filter({hasText:'Điểm mạnh của tôi'}).waitFor();
    assert.equal(await page.locator('[data-question]').count(),4);
    // Asked first, and told what it means. Changing one's mind costs nothing.
    await press('Xóa cuộc hỏi đáp',unread);
    const sure = area.locator('[data-chat-remove]');
    await sure.locator('h3:focus').waitFor();
    assert.match(await sure.innerText(),/không lấy lại được[\s\S]*Lượt đã dùng không được trả lại/);
    await snap('chat-remove');
    await press('Giữ lại');
    await focused('.chat-remove > button');
    assert.equal(await page.locator('[data-question]').count(),4);
    await press('Xóa cuộc hỏi đáp',area.locator('.chat-remove'));
    await press('Xóa hẳn');
    await focused('#chat-title');
    await area.getByRole('status').filter({hasText:'Đã xóa cuộc hỏi đáp.'}).waitFor();
    assert.equal(await page.locator('[data-question],.chat-remove').count(),0);
    await left(3);
  } else if (phase === 'chat-wait') {
    await ask(HELD);
    await turn('queued').waitFor();
    await left(2);
  } else if (phase === 'chat-off') {
    // The stage script changed the settings meanwhile.
    await desk.reload();
    await press('AI',desk);
    await desk.locator('[data-ai-chat-state=on]').waitFor();
    await save({},'off');
    await stop('off').getByText(/bị tắt trong lúc đang chờ.*Bạn không mất lượt/).waitFor({timeout:20000});
    await area.locator('[data-chat-closed]').filter({hasText:'Các câu đã hỏi vẫn đọc được'}).waitFor();
    assert.equal(await area.locator('[data-chat-ask]').count(),0);
    await quiet(true);
    await snap('chat-off');
    await desk.context().close();
  } else throw new Error('Unexpected phase');
  assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length && !document.cookie));
};
