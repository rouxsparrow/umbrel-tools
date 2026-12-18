import { lang } from './store'

const D = {
  champions: ['Tướng', 'Champions'], items: ['Trang bị', 'Items'], status: ['Dữ liệu', 'Data'],
  search: ['Tìm tướng, trang bị…', 'Search champions, items…'], all: ['Tất cả', 'All'],
  pinned: ['Đã ghim', 'Pinned'], pin: ['Ghim', 'Pin'], unpin: ['Bỏ ghim', 'Unpin'],
  rank: ['Hạng', 'Rank'], wrShort: ['Thắng', 'Win'], pickShort: ['Chọn', 'Pick'], banShort: ['Cấm', 'Ban'], filters: ['Bộ lọc', 'Filters'], winrate: ['Tỉ lệ thắng', 'Win rate'], pickrate: ['Tỉ lệ chọn', 'Pick rate'],
  banrate: ['Tỉ lệ cấm', 'Ban rate'], ban: ['Cấm', 'Ban'], games: ['trận', 'games'], name: ['Tên', 'Name'],
  patch_buff: ['Buff', 'Buff'], patch_nerf: ['Nerf', 'Nerf'], patch_change: ['Đổi', 'Change'], patch_new: ['Mới', 'New'],
  patchNotice: ['Patch', 'Patch'], patchNoticeSub: ['thay đổi tướng/trang bị anh đã ghim', 'changed things you pinned'],
  patchNotes: ['Xem patch notes', 'Patch notes'], seen: ['Đã xem', 'Seen'],
  champHistory: ['Thay đổi qua các patch', 'Patch changes'], showAll: ['Xem tất cả', 'Show all'], showLess: ['Thu gọn', 'Show less'],
  sortDesc: ['Giảm dần', 'Descending'],
  sortAsc: ['Tăng dần', 'Ascending'],
  sortBy: ['Sắp xếp', 'Sort'], cost: ['Giá', 'Cost'], recent: ['Patch gần nhất', 'Recently changed'],
  build: ['Build', 'Build'], guideBuild: ['Build khuyên dùng', 'Recommended build'],
  start: ['Khởi đầu', 'Starting'], core: ['Đồ chính', 'Core'], boots: ['Giày', 'Boots'], final: ['Đủ đồ', 'Full build'],
  runes: ['Ngọc', 'Runes'], spells: ['Phép bổ trợ', 'Summoner spells'],
  runePrimary: ['Nhánh chính', 'Primary'], runeSecondary: ['Nhánh phụ', 'Secondary'],
  compare: ['So sánh', 'Comparisons'], examples: ['Tướng tiêu biểu', 'Champion examples'], metaPower: ['Thời điểm mạnh', 'Power window'],
  metaCue: ['Gợi ý draft', 'Draft cue'], metaWant: ['Cần', 'Looking for'], signature: ['Đặc trưng', 'Signature'],
  bracket: ['Bậc rank', 'Rank bracket'], br1: ['Kim Cương+', 'Diamond+'], br2: ['Cao Thủ+', 'Master+'], br3: ['Thách Đấu', 'Challenger'],
  br4: ['Huyền Thoại', 'Legendary'], txSrc: ['Số liệu chính thức Tencent (server Trung Quốc)', 'Official Tencent stats (Chinese server)'],
  tier: ['Bậc', 'Tier'], noLaneData: ['Chưa đủ trận ở đường này', 'Not enough games in this lane'],
  popTitle: ['Build phổ biến', 'Most used builds'], popBuilds: ['Build', 'Builds'], popItems: ['Trang bị', 'Items'],
  popNote: ['Từ {n} người chơi top Trung Quốc ({d}). Tỉ lệ thắng là của người chơi trên tướng này, không riêng cho build.',
    'From {n} top Chinese players ({d}). Win rate is the players\' overall rate on this champion, not of the build alone.'],
  popPlayers: ['người chơi', 'players'], popUsage: ['Dùng', 'Usage'], popSlot: ['Vị trí món 1 / 2 / 3', 'As 1st / 2nd / 3rd item'],
  popBoots: ['Giày', 'Boots'], popNights: ['{n} đêm', '{n} nights'],
  cnStats: ['Thống kê Kim Cương+ server Trung Quốc', 'CN Diamond+ statistics'],
  cnCores: ['Build lõi phổ biến', 'Popular core builds'], cnBoots: ['Giày', 'Boots'], cnRunes: ['Trang ngọc', 'Rune pages'],
  cnSpells: ['Phép bổ trợ', 'Spells'],
  chinaTop: ['Top builds từ Trung Quốc', 'Top builds from China'],
  chinaTopSub: ['Build của những người chơi tướng này giỏi nhất server Trung Quốc. Số nhỏ #… là hạng trong top 25 tướng này ở CN.', 'What the best players of this champion in China build. The small #… is their place in China’s top 25 for this champion.'],
  cnRankTip: ['Top 25 của tướng được chia theo đường người đó chơi, nên mỗi danh sách chỉ có một phần trong 25 người', 'China’s top 25 for a champion is split by the lane each player plays, so each list holds only part of the 25'],
  player: ['Người chơi', 'Player'], points: ['Điểm', 'Points'],
  matchups: ['Đối đầu', 'Matchups'], strongVs: ['Mạnh khi gặp', 'Strong against'], weakVs: ['Yếu khi gặp', 'Weak against'],
  easy: ['Đối đầu dễ', 'Easy matchups'], hard: ['Đối đầu khó', 'Hard matchups'],
  abilities: ['Kỹ năng', 'Abilities'], skillOrder: ['Thứ tự nâng kỹ năng', 'Skill order'],
  tips: ['Mẹo', 'Tips'], lane: ['Đường', 'Lane'], mainLane: ['đường chính', 'main lane'],
  noData: ['Chưa có dữ liệu', 'No data'],
  firstCrawl: ['App đang tải dữ liệu lần đầu (khoảng 20–30 phút). Trang tự hiện khi xong.', 'The first data crawl is running (about 20–30 minutes). The app appears when it is done.'],
  firstCrawlLink: ['Xem tiến độ', 'See progress'], loading: ['Đang tải…', 'Loading…'], back: ['Quay lại', 'Back'],
  close: ['Đóng', 'Close'], showMore: ['Xem thêm', 'Show more'], showLess: ['Thu gọn', 'Show less'],
  stats: ['Chỉ số', 'Stats'], passives: ['Nội tại / kích hoạt', 'Passives / actives'],
  recipe: ['Công thức', 'Build path'], buildsInto: ['Lên thành', 'Builds into'], related: ['Món liên quan', 'Related items'],
  usedBy: ['Tướng hay lên', 'Champions who build it'], history: ['Lịch sử cân bằng', 'Patch history'],
  when: ['Khi nào nên mua', 'When to buy'], strategy: ['Tóm tắt chiến thuật', 'Strategic summary'],
  buy: ['Nên mua khi', 'Buy when'], avoid: ['Tránh mua khi', 'Avoid when'], contexts: ['Bối cảnh build', 'Build contexts'],
  mistakes: ['Lỗi thường gặp', 'Common mistakes'], faq: ['Câu hỏi thường gặp', 'FAQ'],
  compare: ['So sánh', 'Compare'], clear: ['Bỏ chọn', 'Clear'], gold: ['vàng', 'gold'],
  timing: ['Thời điểm', 'Timing'], statFilter: ['Chỉ số', 'Stat'], purpose: ['Mục đích', 'Purpose'],
  hideComponents: ['Ẩn món thành phần', 'Hide components'], results: ['kết quả', 'results'],
  alt: ['thay thế', 'alternative'], popular: ['phổ biến', 'popular'], pick: ['chọn', 'pick'],
  sources: ['Nguồn', 'Sources'], updated: ['Cập nhật', 'Updated'], video: ['Video kỹ năng', 'Ability preview'],
  passive: ['Nội tại', 'Passive'],
  matchup: ['Đối đầu', 'Matchup'], youPlay: ['Bạn chơi', 'You play'], enemyTeam: ['Đội địch', 'Enemy team'],
  pickYours: ['Chọn tướng của bạn', 'Pick your champion'], pickEnemy: ['Thêm tướng địch', 'Add an enemy'],
  matchupHint: ['Chọn tướng của bạn và 1–5 tướng địch. Một tướng địch: xem đối đầu trực tiếp. Nhiều tướng: gợi ý đồ theo cả đội hình.', 'Pick your champion and 1–5 enemies. One enemy: head-to-head. Several: item advice for the whole team.'],
  suggestions: ['Gợi ý trang bị', 'Item suggestions'], threats: ['Đội địch có gì', 'Enemy profile'],
  noSuggest: ['Không có tình huống đặc biệt: cứ lên build chuẩn.', 'Nothing unusual: stick to the standard build.'],
  youUse: ['build của bạn hay dùng', 'in your usual build'], headToHead: ['Đối đầu trực tiếp', 'Head to head'],
  noDirect: ['Chưa có số liệu đối đầu trực tiếp giữa hai tướng này. Xem đặc điểm và kỹ năng bên dưới.', 'No direct matchup numbers for this pair. See traits and abilities below.'],
  watchOut: ['Kỹ năng cần để ý', 'Abilities to watch'], theyBuild: ['Đối thủ thường lên', 'They usually build'],
  dmgSplit: ['Kiểu sát thương', 'Damage split'], physical: ['Vật lý', 'Physical'], magic: ['Phép', 'Magic'],
  rDmg: ['Sát thương', 'Damage'], rTough: ['Độ trâu', 'Toughness'], rCc: ['Khống chế', 'Control'], rMob: ['Cơ động', 'Mobility'], rUtil: ['Hỗ trợ', 'Utility'],
  heals: ['Hồi máu', 'Healing'], shields: ['Khiên', 'Shields'], hardCc: ['Khống chế cứng', 'Hard CC'], tanky: ['Tank', 'Tanks'],
  assassins: ['Sát thủ / dồn', 'Burst'], marksmen: ['Đánh thường', 'Auto-attackers'], mobileC: ['Cơ động cao', 'Very mobile'],
  heuristic: ['Gợi ý do Claude viết dựa trên đặc điểm tướng (loại tướng, kiểu sát thương, kỹ năng hồi máu/khiên/khống chế), không phải số liệu trận đấu.', 'Advice written by Claude from champion traits (class, damage type, healing/shield/CC abilities), not from match data.'],
  buildClass: ['Kiểu build', 'Build type'], skills: ['chiêu', 'abilities'], spell: ['Phép', 'Spell'],
  invuln: ['Không thể chọn', 'Untargetable'],
  buildsTitle: ['Build', 'Builds'], srcGuide: ['Bài hướng dẫn wildlegends', 'wildlegends guide'], srcWrc: ['Build theo tình huống, dữ liệu ngày', 'Situational builds, data from'],
  wrcCombos: ['Combo nâng cao', 'Advanced combos'], wrcLvl1: ['Dễ', 'Simple'], wrcLvl2: ['Khó', 'Demanding'], wrcLvl3: ['Rất khó', 'Expert'], wrcMinion: ['Lính', 'Minion'],
  wrcBuilds: ['Build', 'Builds'], wrcCounters: ['Khắc chế', 'Counters'], wrcDuos: ['Cặp đôi', 'Synergies'], wrcTips: ['Mẹo & cơ chế', 'Mechanics & tips'],
  wrcSaved: ['dữ liệu ngày', 'data from'], wrcOtherLane: ['wildriftcore không có build cho đường này, đang hiện', 'No wildriftcore build for this lane, showing'],
  wrc_bruiser: ['Đấu sĩ', 'Bruiser'], 'wrc_vs-ad': ['Chống AD', 'Vs AD'], 'wrc_vs-ap': ['Chống AP', 'Vs AP'], wrc_utility: ['Hỗ trợ', 'Utility'], wrc_poke: ['Cấu máu', 'Poke'], wrc_engage: ['Mở giao tranh', 'Engage'],
  wrc_standard: ['Chuẩn', 'Standard'], 'wrc_anti-tank': ['Chống tank', 'Anti-tank'], wrc_safety: ['An toàn', 'Safety'], wrc_sustain: ['Trụ lâu', 'Sustain'],
  wrcWhen: ['Khi nào chọn', 'When to pick'], wrcDraft: ['Đội hình ví dụ', 'Example draft'], wrcSituational: ['Đồ tình huống', 'Situational items'],
  wrcInstead: ['thay', 'instead of'], wrcVs: ['Đồ theo đối thủ khó', 'Item vs hard matchups'], wrcKeyItem: ['Món chủ chốt', 'Key item'],
  wrcHard: ['Khắc chế cứng', 'Hard counters'], wrcUnfav: ['Bất lợi', 'Unfavorable'], wrcSkill: ['Tuỳ kỹ năng', 'Skill matchups'], wrcFav: ['Có lợi', 'Favorable'],
  wrcKey: ['Điểm quyết định', 'Deciding interaction'], wrcHow: ['Cách chơi', 'How to play'],
  wrcEdgeNote: ['Số +/− là mức lợi thế của đối thủ theo wildriftcore: + là đối thủ mạnh hơn, − là bạn mạnh hơn.', 'The +/− is the opponent’s edge per wildriftcore: + favours them, − favours you.'],
  wrcComps: ['Đội hình hợp', 'Best compositions'], wrcTraps: ['Đội hình nên tránh', 'Composition traps'],
  wrcMech: ['Mẹo cơ chế', 'Mechanical tips'], wrcMistakes: ['Lỗi thường gặp', 'Common mistakes'], wrcInter: ['Tương tác đáng chú ý', 'Notable interactions'],
  meVsThem: ['Tỉ lệ thắng của', 'Win rate of'], vs: ['khi gặp', 'vs'],
}
export const t = k => (D[k] ? D[k][lang.value === 'en' ? 1 : 0] : k)
export const L = o => (o == null ? '' : typeof o === 'string' || Array.isArray(o) ? o : o[lang.value] ?? o.vi ?? o.en ?? '')

export const LANES = ['Top', 'Jungle', 'Mid', 'ADC', 'Support']
const LANE_VI = { Top: 'Đường trên', Jungle: 'Đi rừng', Mid: 'Đường giữa', ADC: 'Xạ thủ', Support: 'Hỗ trợ' }
export const laneName = l => (lang.value === 'en' ? l : LANE_VI[l] || l)

const STAT = {
  ad: ['Sát thương vật lý', 'Attack damage'], ap: ['Sức mạnh phép', 'Ability power'], crit: ['Chí mạng', 'Crit'],
  as: ['Tốc đánh', 'Attack speed'], armorpen: ['Xuyên giáp', 'Armor pen'], magicpen: ['Xuyên phép', 'Magic pen'],
  hp: ['Máu', 'Health'], armor: ['Giáp', 'Armor'], mr: ['Kháng phép', 'Magic resist'], haste: ['Hồi chiêu', 'Ability haste'],
  lifesteal: ['Hút máu', 'Lifesteal'], ms: ['Tốc chạy', 'Move speed'], mana: ['Mana', 'Mana'],
  healshield: ['Hồi máu / khiên', 'Heal & shield'],
}
export const statName = k => (STAT[k] ? STAT[k][lang.value === 'en' ? 1 : 0] : k)
const TIME = {
  'EARLY GAME': ['Đầu trận', 'Early game'], 'EARLY MID GAME': ['Đầu–giữa trận', 'Early–mid game'],
  'EARLY SCALING': ['Mua sớm để scale', 'Early scaling'], 'MID GAME': ['Giữa trận', 'Mid game'],
  'LATE GAME': ['Cuối trận', 'Late game'],
}
export const TIMES = Object.keys(TIME)
export const timeName = k => (TIME[k] ? TIME[k][lang.value === 'en' ? 1 : 0] : k)
export const SKILL = { passive: ['Nội tại', 'Passive'], q: ['Q', 'Q'], w: ['W', 'W'], e: ['E', 'E'], r: ['R', 'R'] }
export const skillName = k => (SKILL[k] ? SKILL[k][lang.value === 'en' ? 1 : 0] : k)
export const wrClass = v => (v == null ? 'text-mist-400' : v >= 52 ? 'text-win' : v < 48.5 ? 'text-loss' : 'text-mist-100')
export const pct = (v, d = 1) => (v == null ? '–' : `${Number(v).toFixed(d)}%`)
