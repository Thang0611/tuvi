/** Made-up pages that show the shape of a report. No real person, no calculation and no book. */
import type {TemplateId} from "../../lib/reports";

export type Sample={title:string;lines:string[]};

const chart:Sample={title:"Lá số (Tử Vi)",lines:["Người Mẫu, sinh ngày 01/01/2000 (dữ liệu bịa)",
  "Cung Mệnh: sao Mẫu A, sao Mẫu B","Cục: Cục mẫu"]};
const article:Sample={title:"Cung Mệnh (Tử Vi)",lines:["Sách nói: đây là chỗ in câu trích mẫu.",
  "AI suy ra: đây là chỗ in lời giải mẫu.","Căn cứ: lá số có sao Mẫu A. Sách mẫu, trang 0."]};

export const samples:Record<TemplateId,Sample[]>={
  "bao-cao-1":[chart,article,{title:"Năm xem (Tử Vi)",lines:["Năm mẫu 2000","Đại vận: cung Mẫu","Tiểu hạn: cung Mẫu"]}],
  "song-he-1":[chart,article,
    {title:"Bốn trụ (Bát Tự)",lines:["Bát Tự · Trụ năm: Giáp Tý (ví dụ bịa)","Bát Tự · Nhật Chủ: Bính, Dương Hỏa",
      "Bát Tự · Vượng suy: chưa có bộ quy tắc được duyệt nên máy không kết luận."]},
    {title:"Điểm chung và khác biệt",lines:["Tử Vi · Chiều đại vận: Thuận","Bát Tự · Chiều đại vận: Nghịch",
      "Hai hệ tính khác nhau. Báo cáo không lấy trung bình."]}],
};
