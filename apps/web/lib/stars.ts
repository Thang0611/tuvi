/**
 * Các sao bộ lập đang an, chỉ gồm dữ kiện từ bảng luật trong mã (src/domain/tuvi_rules.py và
 * tuvi_engine.py). tests/unit/test_star_pages.py đọc khối JSON giữa hai dấu mốc và an thử từng sao,
 * nên sửa luật mà quên sửa ở đây thì ca kiểm sẽ báo. Không có lời giải nghĩa: chưa có nguồn được duyệt.
 * Cung đánh số Tý=0 đến Hợi=11, Can Giáp=0 đến Quý=9.
 */
import {plain} from "./que.ts";

const DATA: unknown = /* du-lieu */ [
{"name": "Tử Vi", "slug": "tu-vi", "group": "tu_vi", "place": {"t": "tuvi"}, "brightness": "BĐMBVMMĐMBVB"},
{"name": "Thiên Cơ", "slug": "thien-co", "group": "tu_vi", "place": {"t": "offset", "of": "Tử Vi", "k": -1}, "brightness": "ĐĐHMMVĐĐVMMH"},
{"name": "Thái Dương", "slug": "thai-duong", "group": "tu_vi", "place": {"t": "offset", "of": "Tử Vi", "k": -3}, "brightness": "HĐVVVMMĐHHHH"},
{"name": "Vũ Khúc", "slug": "vu-khuc", "group": "tu_vi", "place": {"t": "offset", "of": "Tử Vi", "k": -4}, "brightness": "VMVĐMHVMVĐMH"},
{"name": "Thiên Đồng", "slug": "thien-dong", "group": "tu_vi", "place": {"t": "offset", "of": "Tử Vi", "k": -5}, "brightness": "VHMĐHĐHHMHHĐ"},
{"name": "Liêm Trinh", "slug": "liem-trinh", "group": "tu_vi", "place": {"t": "offset", "of": "Tử Vi", "k": -8}, "brightness": "VĐVHMHVĐVHMH"},
{"name": "Thiên Phủ", "slug": "thien-phu", "group": "thien_phu", "place": {"t": "mirror", "of": "Tử Vi"}, "brightness": "MBMBVĐMĐMBVĐ"},
{"name": "Thái Âm", "slug": "thai-am", "group": "thien_phu", "place": {"t": "offset", "of": "Thiên Phủ", "k": 1}, "brightness": "VĐHHHHHĐVMMM"},
{"name": "Tham Lang", "slug": "tham-lang", "group": "thien_phu", "place": {"t": "offset", "of": "Thiên Phủ", "k": 2}, "brightness": "HMĐHVHHMĐHVH"},
{"name": "Cự Môn", "slug": "cu-mon", "group": "thien_phu", "place": {"t": "offset", "of": "Thiên Phủ", "k": 3}, "brightness": "VHVMHHVHĐMHĐ"},
{"name": "Thiên Tướng", "slug": "thien-tuong", "group": "thien_phu", "place": {"t": "offset", "of": "Thiên Phủ", "k": 4}, "brightness": "VĐMHVĐVĐMHVĐ"},
{"name": "Thiên Lương", "slug": "thien-luong", "group": "thien_phu", "place": {"t": "offset", "of": "Thiên Phủ", "k": 5}, "brightness": "VĐVVMHMĐVHMH"},
{"name": "Thất Sát", "slug": "that-sat", "group": "thien_phu", "place": {"t": "offset", "of": "Thiên Phủ", "k": 6}, "brightness": "MĐMHHVMĐMHHV"},
{"name": "Phá Quân", "slug": "pha-quan", "group": "thien_phu", "place": {"t": "offset", "of": "Thiên Phủ", "k": 10}, "brightness": "MVHHĐHMVHHĐH"},
{"name": "Văn Xương", "slug": "van-xuong", "group": "gio", "place": {"t": "count", "start": 10, "dir": -1, "by": "gio"}, "brightness": null},
{"name": "Văn Khúc", "slug": "van-khuc", "group": "gio", "place": {"t": "count", "start": 4, "dir": 1, "by": "gio"}, "brightness": null},
{"name": "Địa Không", "slug": "dia-khong", "group": "gio", "place": {"t": "count", "start": 11, "dir": -1, "by": "gio"}, "brightness": "HHĐHHĐHHĐHHĐ"},
{"name": "Địa Kiếp", "slug": "dia-kiep", "group": "gio", "place": {"t": "count", "start": 11, "dir": 1, "by": "gio"}, "brightness": "HHĐHHĐHHĐHHĐ"},
{"name": "Thai Phụ", "slug": "thai-phu", "group": "gio", "place": {"t": "offset", "of": "Văn Khúc", "k": 2}, "brightness": null},
{"name": "Phong Cáo", "slug": "phong-cao", "group": "gio", "place": {"t": "offset", "of": "Văn Khúc", "k": -2}, "brightness": null},
{"name": "Hỏa Tinh", "slug": "hoa-tinh", "group": "gio", "place": {"t": "hoalinh", "which": "hoa", "table": [2, 3, 1, 9, 2, 3, 1, 9, 2, 3, 1, 9]}, "brightness": "HHĐĐĐĐĐHHHHH"},
{"name": "Linh Tinh", "slug": "linh-tinh", "group": "gio", "place": {"t": "hoalinh", "which": "linh", "table": [10, 10, 3, 10, 10, 10, 3, 10, 10, 10, 3, 10]}, "brightness": "HHĐĐĐĐĐHHHHH"},
{"name": "Tả Phù", "slug": "ta-phu", "group": "thang", "place": {"t": "count", "start": 4, "dir": 1, "by": "thang"}, "brightness": null},
{"name": "Hữu Bật", "slug": "huu-bat", "group": "thang", "place": {"t": "count", "start": 10, "dir": -1, "by": "thang"}, "brightness": null},
{"name": "Thiên Hình", "slug": "thien-hinh", "group": "thang", "place": {"t": "count", "start": 9, "dir": 1, "by": "thang"}, "brightness": null},
{"name": "Thiên Riêu", "slug": "thien-rieu", "group": "thang", "place": {"t": "count", "start": 1, "dir": 1, "by": "thang"}, "brightness": null},
{"name": "Thiên Y", "slug": "thien-y", "group": "thang", "place": {"t": "count", "start": 1, "dir": 1, "by": "thang"}, "brightness": null},
{"name": "Thiên Giải", "slug": "thien-giai", "group": "thang", "place": {"t": "count", "start": 8, "dir": 1, "by": "thang"}, "brightness": null},
{"name": "Địa Giải", "slug": "dia-giai", "group": "thang", "place": {"t": "count", "start": 7, "dir": 1, "by": "thang"}, "brightness": null},
{"name": "Tam Thai", "slug": "tam-thai", "group": "ngay", "place": {"t": "day", "of": "Tả Phù", "dir": 1, "shift": 0}, "brightness": null},
{"name": "Bát Tọa", "slug": "bat-toa", "group": "ngay", "place": {"t": "day", "of": "Hữu Bật", "dir": -1, "shift": 0}, "brightness": null},
{"name": "Ân Quang", "slug": "an-quang", "group": "ngay", "place": {"t": "day", "of": "Văn Xương", "dir": 1, "shift": -1}, "brightness": null},
{"name": "Thiên Quý", "slug": "thien-quy", "group": "ngay", "place": {"t": "day", "of": "Văn Khúc", "dir": -1, "shift": 1}, "brightness": null},
{"name": "Lộc Tồn", "slug": "loc-ton", "group": "can", "place": {"t": "table", "by": "can", "table": [2, 3, 5, 6, 5, 6, 8, 9, 11, 0]}, "brightness": null},
{"name": "Kình Dương", "slug": "kinh-duong", "group": "can", "place": {"t": "offset", "of": "Lộc Tồn", "k": 1}, "brightness": "HĐHHĐHHĐHHĐH"},
{"name": "Đà La", "slug": "da-la", "group": "can", "place": {"t": "offset", "of": "Lộc Tồn", "k": -1}, "brightness": "HĐHHĐHHĐHHĐH"},
{"name": "Thiên Khôi", "slug": "thien-khoi", "group": "can", "place": {"t": "table", "by": "can", "table": [1, 0, 11, 11, 1, 0, 6, 6, 3, 3]}, "brightness": null},
{"name": "Thiên Việt", "slug": "thien-viet", "group": "can", "place": {"t": "table", "by": "can", "table": [7, 8, 9, 9, 7, 8, 2, 2, 5, 5]}, "brightness": null},
{"name": "Quốc Ấn", "slug": "quoc-an", "group": "can", "place": {"t": "offset", "of": "Lộc Tồn", "k": 8}, "brightness": null},
{"name": "Đường Phù", "slug": "duong-phu", "group": "can", "place": {"t": "offset", "of": "Lộc Tồn", "k": -7}, "brightness": null},
{"name": "Văn Tinh", "slug": "van-tinh", "group": "can", "place": {"t": "offset", "of": "Lộc Tồn", "k": 3}, "brightness": null},
{"name": "Lưu Hà", "slug": "luu-ha", "group": "can", "place": {"t": "table", "by": "can", "table": [9, 10, 7, 8, 5, 6, 3, 4, 11, 2]}, "brightness": null},
{"name": "Thiên Trù", "slug": "thien-tru", "group": "can", "place": {"t": "table", "by": "can", "table": [5, 6, 0, 5, 6, 8, 2, 6, 9, 10]}, "brightness": null},
{"name": "Thiên Quan", "slug": "thien-quan", "group": "can", "place": {"t": "table", "by": "can", "table": [7, 4, 5, 2, 3, 9, 11, 9, 10, 6]}, "brightness": null},
{"name": "Thiên Phúc", "slug": "thien-phuc", "group": "can", "place": {"t": "table", "by": "can", "table": [9, 8, 0, 11, 3, 2, 6, 5, 6, 5]}, "brightness": null},
{"name": "Bác Sĩ", "slug": "bac-si", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 0}, "brightness": null},
{"name": "Lực Sĩ", "slug": "luc-si", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 1}, "brightness": null},
{"name": "Thanh Long", "slug": "thanh-long", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 2}, "brightness": null},
{"name": "Tiểu Hao", "slug": "tieu-hao", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 3}, "brightness": null},
{"name": "Tướng Quân", "slug": "tuong-quan", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 4}, "brightness": null},
{"name": "Tấu Thư", "slug": "tau-thu", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 5}, "brightness": null},
{"name": "Phi Liêm", "slug": "phi-liem", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 6}, "brightness": null},
{"name": "Hỷ Thần", "slug": "hy-than", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 7}, "brightness": null},
{"name": "Bệnh Phù", "slug": "benh-phu", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 8}, "brightness": null},
{"name": "Đại Hao", "slug": "dai-hao", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 9}, "brightness": null},
{"name": "Phục Binh", "slug": "phuc-binh", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 10}, "brightness": null},
{"name": "Quan Phủ", "slug": "quan-phu-bac-si", "group": "bac_si", "place": {"t": "ring", "of": "Lộc Tồn", "k": 11}, "brightness": null},
{"name": "Thái Tuế", "slug": "thai-tue", "group": "thai_tue", "place": {"t": "count", "start": 0, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Thiếu Dương", "slug": "thieu-duong", "group": "thai_tue", "place": {"t": "count", "start": 1, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Tang Môn", "slug": "tang-mon", "group": "thai_tue", "place": {"t": "count", "start": 2, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Thiếu Âm", "slug": "thieu-am", "group": "thai_tue", "place": {"t": "count", "start": 3, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Quan Phù", "slug": "quan-phu", "group": "thai_tue", "place": {"t": "count", "start": 4, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Tử Phù", "slug": "tu-phu", "group": "thai_tue", "place": {"t": "count", "start": 5, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Tuế Phá", "slug": "tue-pha", "group": "thai_tue", "place": {"t": "count", "start": 6, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Long Đức", "slug": "long-duc", "group": "thai_tue", "place": {"t": "count", "start": 7, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Bạch Hổ", "slug": "bach-ho", "group": "thai_tue", "place": {"t": "count", "start": 8, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Phúc Đức", "slug": "phuc-duc", "group": "thai_tue", "place": {"t": "count", "start": 9, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Điếu Khách", "slug": "dieu-khach", "group": "thai_tue", "place": {"t": "count", "start": 10, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Trực Phù", "slug": "truc-phu", "group": "thai_tue", "place": {"t": "count", "start": 11, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Thiên Không", "slug": "thien-khong", "group": "chi", "place": {"t": "count", "start": 1, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Thiên Mã", "slug": "thien-ma", "group": "chi", "place": {"t": "table", "by": "chi", "table": [2, 11, 8, 5, 2, 11, 8, 5, 2, 11, 8, 5]}, "brightness": null},
{"name": "Đào Hoa", "slug": "dao-hoa", "group": "chi", "place": {"t": "table", "by": "chi", "table": [9, 6, 3, 0, 9, 6, 3, 0, 9, 6, 3, 0]}, "brightness": null},
{"name": "Hoa Cái", "slug": "hoa-cai", "group": "chi", "place": {"t": "table", "by": "chi", "table": [4, 1, 10, 7, 4, 1, 10, 7, 4, 1, 10, 7]}, "brightness": null},
{"name": "Kiếp Sát", "slug": "kiep-sat", "group": "chi", "place": {"t": "table", "by": "chi", "table": [5, 2, 11, 8, 5, 2, 11, 8, 5, 2, 11, 8]}, "brightness": null},
{"name": "Cô Thần", "slug": "co-than", "group": "chi", "place": {"t": "table", "by": "chi", "table": [2, 2, 5, 5, 5, 8, 8, 8, 11, 11, 11, 2]}, "brightness": null},
{"name": "Quả Tú", "slug": "qua-tu", "group": "chi", "place": {"t": "table", "by": "chi", "table": [10, 10, 1, 1, 1, 4, 4, 4, 7, 7, 7, 10]}, "brightness": null},
{"name": "Phá Toái", "slug": "pha-toai", "group": "chi", "place": {"t": "table", "by": "chi", "table": [5, 1, 9, 5, 1, 9, 5, 1, 9, 5, 1, 9]}, "brightness": null},
{"name": "Thiên Khốc", "slug": "thien-khoc", "group": "chi", "place": {"t": "count", "start": 6, "dir": -1, "by": "chi"}, "brightness": null},
{"name": "Thiên Hư", "slug": "thien-hu", "group": "chi", "place": {"t": "count", "start": 6, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Long Trì", "slug": "long-tri", "group": "chi", "place": {"t": "count", "start": 4, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Phượng Các", "slug": "phuong-cac", "group": "chi", "place": {"t": "count", "start": 10, "dir": -1, "by": "chi"}, "brightness": null},
{"name": "Giải Thần", "slug": "giai-than", "group": "chi", "place": {"t": "count", "start": 10, "dir": -1, "by": "chi"}, "brightness": null},
{"name": "Hồng Loan", "slug": "hong-loan", "group": "chi", "place": {"t": "count", "start": 3, "dir": -1, "by": "chi"}, "brightness": null},
{"name": "Thiên Hỷ", "slug": "thien-hy", "group": "chi", "place": {"t": "count", "start": 9, "dir": -1, "by": "chi"}, "brightness": null},
{"name": "Thiên Đức", "slug": "thien-duc", "group": "chi", "place": {"t": "count", "start": 9, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Nguyệt Đức", "slug": "nguyet-duc", "group": "chi", "place": {"t": "count", "start": 5, "dir": 1, "by": "chi"}, "brightness": null},
{"name": "Thiên Tài", "slug": "thien-tai", "group": "cung", "place": {"t": "from_palace", "of": "menh"}, "brightness": null},
{"name": "Thiên Thọ", "slug": "thien-tho", "group": "cung", "place": {"t": "from_palace", "of": "than"}, "brightness": null},
{"name": "Đẩu Quân", "slug": "dau-quan", "group": "chi", "place": {"t": "dauquan"}, "brightness": null},
{"name": "Thiên Thương", "slug": "thien-thuong", "group": "cung", "place": {"t": "palace", "k": 5}, "brightness": null},
{"name": "Thiên Sứ", "slug": "thien-su", "group": "cung", "place": {"t": "palace", "k": 7}, "brightness": null},
{"name": "Thiên La", "slug": "thien-la", "group": "cung", "place": {"t": "fixed", "at": 4}, "brightness": null},
{"name": "Địa Võng", "slug": "dia-vong", "group": "cung", "place": {"t": "fixed", "at": 10}, "brightness": null}
] /* het-du-lieu */;

export const BRANCHES = ["Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi"] as const;
export const STEMS = ["Giáp", "Ất", "Bính", "Đinh", "Mậu", "Kỷ", "Canh", "Tân", "Nhâm", "Quý"] as const;
export const BRIGHTNESS_NAMES: Record<string, string> = {M: "Miếu", V: "Vượng", "Đ": "Đắc", B: "Bình", H: "Hãm"};
export const GROUPS = {
  tu_vi: "Chính tinh, nhóm Tử Vi", thien_phu: "Chính tinh, nhóm Thiên Phủ", gio: "Phụ tinh theo giờ sinh",
  thang: "Phụ tinh theo tháng sinh", ngay: "Phụ tinh theo ngày sinh", can: "Phụ tinh theo Can năm sinh",
  chi: "Phụ tinh theo Chi năm sinh", bac_si: "Vòng Bác Sĩ", thai_tue: "Vòng Thái Tuế",
  cung: "Phụ tinh theo cung",
} as const;

export type Place =
  | {t: "tuvi"} | {t: "mirror"; of: string} | {t: "offset"; of: string; k: number}
  | {t: "count"; start: number; dir: 1 | -1; by: "gio" | "thang" | "chi"}
  | {t: "hoalinh"; which: "hoa" | "linh"; table: number[]}
  | {t: "day"; of: string; dir: 1 | -1; shift: number}
  | {t: "table"; by: "can" | "chi"; table: number[]}
  | {t: "ring"; of: string; k: number}
  | {t: "from_palace"; of: "menh" | "than"} | {t: "palace"; k: number} | {t: "dauquan"} | {t: "fixed"; at: number};

export type Star = {name: string; slug: string; group: keyof typeof GROUPS; place: Place; brightness: string | null};

export const STARS = DATA as readonly Star[];
export const isMajor = (star: Star): boolean => star.group === "tu_vi" || star.group === "thien_phu";
export const starAt = (slug: string): Star | null => STARS.find(star => star.slug === slug) ?? null;

export function searchStars(query: string, group = ""): Star[] {
  const wanted = plain(query);
  return STARS.filter(star => (!group || star.group === group) && plain(star.name).includes(wanted));
}

const branch = (index: number): string => BRANCHES[((index % 12) + 12) % 12]!;
const way = (dir: number): string => dir === 1 ? "thuận" : "nghịch";
const UNIT = {gio: "giờ", thang: "tháng", chi: "năm"} as const;

function steps(of: string, k: number): string {
  if (k === 0) return `Đứng cùng cung với sao ${of}.`;
  return `Từ cung có sao ${of}, đi ${way(Math.sign(k))} ${Math.abs(k)} cung.`;
}

/** Cách an, viết bằng lời từ đúng dữ liệu mà ca kiểm đã so với bộ lập. */
export function placement(star: Star): string[] {
  const place = star.place;
  switch (place.t) {
    case "tuvi": return [
      "Dựa vào Cục (2 đến 6) và ngày sinh âm lịch.",
      "Tìm số nhỏ nhất cần cộng thêm vào ngày sinh để chia hết cho số Cục. Lấy thương, đếm thuận từ cung Dần (Dần là 1).",
      "Nếu số cộng thêm là lẻ thì lùi lại đúng số cung ấy, nếu chẵn thì tiến thêm.",
    ];
    case "mirror": return [`Đối xứng với sao ${place.of} qua trục Dần, Thân (ví dụ ${place.of} ở Mão thì sao này ở Sửu).`];
    case "offset": return [steps(place.of, place.k)];
    case "count": {
      if (star.group === "thai_tue") return [place.start === 0 ? "Ở cung trùng với Chi năm sinh, đầu vòng Thái Tuế." :
        `Trong vòng Thái Tuế: từ cung trùng với Chi năm sinh, đi thuận ${place.start} cung.`];
      const first = place.by === "thang" ? "tháng Giêng" : `${UNIT[place.by]} Tý`;
      return [`Lấy cung ${branch(place.start)} làm ${first}, đếm ${way(place.dir)} đến ${UNIT[place.by]} sinh.`];
    }
    case "hoalinh": return [
      "Cung khởi giờ Tý tùy theo Chi năm sinh (bảng dưới).",
      place.which === "hoa"
        ? "Từ đó đếm đến giờ sinh: Dương nam, Âm nữ đếm thuận; Âm nam, Dương nữ đếm nghịch."
        : "Từ đó đếm đến giờ sinh: Dương nam, Âm nữ đếm nghịch; Âm nam, Dương nữ đếm thuận.",
      "Lá số chọn lối \"cùng thuận\" thì cả Hỏa Tinh và Linh Tinh đều đếm thuận.",
    ];
    case "day": return [`Lấy cung có sao ${place.of} làm mồng 1, đếm ${way(place.dir)} đến ngày sinh` +
      (place.shift === 0 ? "." : place.shift === -1 ? ", rồi lùi một cung (theo chiều thuận)."
        : ", rồi tiến một cung (theo chiều thuận).")];
    case "table": return [`Tra theo ${place.by === "can" ? "Can" : "Chi"} của năm sinh (bảng dưới).`];
    case "ring": return [
      place.k === 0 ? `Cùng cung với sao ${place.of}, đầu vòng Bác Sĩ.`
        : `Trong vòng Bác Sĩ: từ cung có sao ${place.of}, đi ${place.k} cung.`,
      ...(place.k === 0 ? [] : ["Dương nam, Âm nữ đi thuận; Âm nam, Dương nữ đi nghịch."]),
    ];
    case "from_palace": return [`Lấy cung ${place.of === "menh" ? "Mệnh" : "an Thân"} làm năm Tý, đếm thuận đến Chi năm sinh.`];
    case "palace": return [`Luôn ở cung ${place.k === 5 ? "Nô Bộc" : "Tật Ách"}.`];
    case "dauquan": return [
      "Lấy cung trùng với Chi năm sinh làm tháng Giêng, đếm nghịch đến tháng sinh.",
      "Lấy cung vừa tới làm giờ Tý, đếm thuận đến giờ sinh.",
    ];
    case "fixed": return [`Luôn ở cung ${branch(place.at)}.`];
  }
}

/** Bảng tra đi kèm cách an: tiêu đề cột đầu và từng hàng. */
export function placementTable(place: Place): {key: string; rows: [string, string][]} | null {
  if (place.t !== "table" && place.t !== "hoalinh") return null;
  const stems = place.t === "table" && place.by === "can";
  return {
    key: stems ? "Can năm sinh" : "Chi năm sinh",
    rows: place.table.map((at, index) => [(stems ? STEMS : BRANCHES)[index]!, branch(at)]),
  };
}
