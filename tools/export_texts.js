// 在本機網頁（http://localhost:...）的瀏覽器主控台貼上執行，
// 會把 audio_texts.json 的內容複製到剪貼簿：各題庫會念到的所有英文
// （題目、方塊單字、聽力、填充完整句、打字文章），以及單字卡會念的單字。
// 情境練習各單元的題目不在這裡，make_audio.py 直接從 index.html 讀。
(()=>{
 const bankTexts=id=>{const b=grade(id);return[...new Set([
  ...(b?b.questions.map(q=>q.en):[]),...(b?b.words:DAILY_WORDS).map(w=>w[1]),
  ...(LISTENING_GROUPS[id]||[]).flat().map(x=>x[1]),
  ...(CLOZE_DATA[id]||[]).map(c=>c[0]+c[1]+c[2]),
  ...(READINGS[id]||[]).flatMap(r=>r[1])])];};
 const out=Object.fromEntries(['g1','g2','g3','g4','g5','g6','g7','g8','g9'].map(id=>[id,bankTexts(id)]));
 out['daily/common']=[...new Set([...ORIGINAL_QUESTIONS.map(q=>q.en),...bankTexts('daily')])];
 const words=new Set();
 for(const q of ALL_QUESTIONS)q.en.split(' ').forEach((tok,i)=>{const k=explanationWord(tok,i,q).key;if(k&&!/[^\x00-\x7f]/.test(k))words.add(k);});
 Object.keys(WORDS).forEach(k=>{if(!/[^\x00-\x7f]/.test(k))words.add(k);});
 out.words=[...words].map(k=>k==='i'?'I':k==='english'?'English':k);
 copy(JSON.stringify(out));
 console.log('已複製到剪貼簿，貼到 tools/audio_texts.json，再執行 python tools/make_audio.py');
})();
