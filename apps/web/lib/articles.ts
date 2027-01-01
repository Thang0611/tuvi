/** Articles for everybody, reviewed through the code. They never enter the store the AI reads. */
export type Article={slug:string;group:string;title:string;about:string;tool:{href:"/"|"/van-han"|"/bat-tu"|"/lich"|"/chon-ngay"|"/gieo-que"|"/sao";text:string};
  parts:{title:string;text:string[]}[];near:string[]};

export const articles:Article[]=[
  {slug:"la-so-tu-vi-gom-nhung-gi",group:"Lá số",title:"Lá số Tử Vi gồm những gì",about:"Mười hai cung, các sao, và phần giữa ghi thông tin sinh.",
    tool:{href:"/",text:"Lập lá số của bạn"},near:["muoi-hai-cung","gio-sinh-quan-trong-the-nao"],parts:[
    {title:"Một bảng mười hai ô",text:["Lá số là một bảng có mười hai ô ở vòng ngoài, mỗi ô gắn với một địa chi từ Tý đến Hợi. Mỗi ô mang tên một cung như Mệnh, Tài Bạch, Quan Lộc. Cung Mệnh đặt ở ô nào là do tháng sinh và giờ sinh quyết định, mười một cung còn lại xếp nối tiếp theo thứ tự cố định."]},
    {title:"Các sao",text:["Mười bốn chính tinh được chia làm hai nhóm, đi theo sao Tử Vi và sao Thiên Phủ. Cung không có chính tinh nào gọi là vô chính diệu. Ngoài ra có các phụ tinh, mỗi sao có cách đặt riêng theo năm, tháng, ngày hoặc giờ sinh."]},
    {title:"Phần giữa",text:["Ô giữa gọi là thiên bàn. Ở đó ghi ngày sinh dương và âm, Can Chi, nạp âm, Cục, chủ Mệnh và chủ Thân. Đọc phần này trước để chắc rằng ngày giờ đã nhập đúng."]}]},
  {slug:"muoi-hai-cung",group:"Lá số",title:"Mười hai cung nói về việc gì",about:"Tên và phạm vi của từng cung, và vì sao phải đọc nhiều cung cùng lúc.",
    tool:{href:"/",text:"Xem mười hai cung trên lá số"},near:["la-so-tu-vi-gom-nhung-gi","tam-hop-va-xung-chieu"],parts:[
    {title:"Phạm vi từng cung",text:["Mệnh: con người và thiên hướng chung. Phụ Mẫu: cha mẹ. Phúc Đức: gia tộc và đời sống tinh thần. Điền Trạch: nhà cửa, đất đai. Quan Lộc: công việc. Nô Bộc: bạn bè, người cộng tác.","Thiên Di: khi ra ngoài, đi xa. Tật Ách: sức khỏe. Tài Bạch: tiền bạc. Tử Tức: con cái. Phu Thê: hôn nhân. Huynh Đệ: anh chị em."]},
    {title:"Không đọc riêng một cung",text:["Một cung luôn được đọc cùng ba cung liên hệ với nó. Muốn biết chuyện công việc, người ta xem Quan Lộc cùng với Mệnh, Tài Bạch và Phu Thê. Cung Thân nằm trùng với một trong mười hai cung và cho biết phần nào được nhấn thêm."]},
    {title:"Về sức khỏe",text:["Trang này không luận cung Tật Ách. Chuyện sức khỏe hãy hỏi bác sĩ."]}]},
  {slug:"tam-hop-va-xung-chieu",group:"Lá số",title:"Tam hợp và xung chiếu",about:"Vì sao chọn một cung thì ba cung khác cũng sáng lên.",
    tool:{href:"/",text:"Bấm thử một cung trên lá số"},near:["muoi-hai-cung","do-sang-cua-sao"],parts:[
    {title:"Tam hợp",text:["Từ một cung, đếm tới bốn ô và tám ô sẽ gặp hai cung tam hợp. Ba cung này tạo thành một nhóm, ví dụ Mệnh, Tài Bạch và Quan Lộc."]},
    {title:"Xung chiếu",text:["Cung nằm đối diện, cách sáu ô, gọi là cung xung chiếu. Mệnh đối với Thiên Di, Quan Lộc đối với Phu Thê, Tài Bạch đối với Phúc Đức."]},
    {title:"Trên lá số của trang",text:["Khi bạn chọn một cung, tam hợp được kẻ nét liền, xung chiếu kẻ nét đứt, để bạn biết cần đọc thêm những ô nào."]}]},
  {slug:"do-sang-cua-sao",group:"Sao",title:"Miếu, Vượng, Đắc, Bình, Hãm là gì",about:"Chữ nhỏ trong ngoặc sau tên sao.",
    tool:{href:"/sao",text:"Tra độ sáng của từng sao"},near:["tu-hoa-la-gi","tam-hop-va-xung-chieu"],parts:[
    {title:"Năm mức",text:["Cùng một sao nhưng đứng ở địa chi khác nhau thì mức sáng khác nhau. Sách xếp từ cao xuống thấp: Miếu, Vượng, Đắc, Bình, Hãm. Trên lá số, các mức được viết tắt M, V, Đ, B, H."]},
    {title:"Sách không hoàn toàn giống nhau",text:["Có những ô mà các sách ghi khác nhau. Trang dùng một bảng cố định, ghi rõ phiên bản, và chưa có chuyên gia đối chứng. Đừng kết luận chỉ từ một chữ trong ngoặc."]}]},
  {slug:"tu-hoa-la-gi",group:"Sao",title:"Tứ Hóa: Lộc, Quyền, Khoa, Kỵ",about:"Bốn nhãn gắn thêm vào sao theo Can của năm.",
    tool:{href:"/",text:"Xem Tứ Hóa trên lá số"},near:["do-sang-cua-sao","dai-van-tieu-han"],parts:[
    {title:"Từ Can năm",text:["Mỗi Can, từ Giáp đến Quý, chỉ định bốn sao nhận Hóa Lộc, Hóa Quyền, Hóa Khoa và Hóa Kỵ. Can năm sinh cho Tứ Hóa của lá số. Can của năm đang xem cho lưu Tứ Hóa của năm đó."]},
    {title:"Hai truyền bản",text:["Sách ghi khác nhau ở vài Can, như Canh, Tân và Nhâm. Trang dùng bảng quen dùng ở Việt Nam và in tên bảng ngay trên lá số."]},
    {title:"Phi hóa",text:["Mỗi cung cũng có một Can riêng, nên từ mỗi cung có thể tìm bốn sao nhận hóa. Đó là phi hóa, một lớp đọc thêm có thể tắt trên lá số."]}]},
  {slug:"dai-van-tieu-han",group:"Hạn",title:"Đại vận, hạn năm, hạn tháng",about:"Ba lớp thời gian và cách chúng chồng lên nhau.",
    tool:{href:"/van-han",text:"Xem vận hạn của bạn"},near:["tu-hoa-la-gi","thang-nhuan"],parts:[
    {title:"Đại vận",text:["Mỗi đại vận dài mười năm và nằm ở một cung. Tuổi bắt đầu bằng số Cục, từ 2 đến 6 tuổi. Nam sinh năm dương và nữ sinh năm âm đi thuận chiều, hai trường hợp còn lại đi ngược chiều."]},
    {title:"Hạn năm",text:["Hạn từng năm, hay tiểu hạn, mỗi năm chuyển một cung. Cung khởi tùy chi năm sinh, nam đi thuận, nữ đi nghịch."]},
    {title:"Hạn tháng và ngày",text:["Từ cung hạn năm, đếm ngược đến tháng sinh rồi đếm xuôi đến giờ sinh sẽ được cung của tháng Giêng. Mỗi tháng sau tiến một cung. Ngày mồng một ở chính cung của tháng, mỗi ngày tiến một cung."]},
    {title:"Đọc theo lớp",text:["Lớp lớn cho bối cảnh, lớp nhỏ cho chi tiết. Trang chỉ nêu cung và sao, không chấm điểm năm tốt hay xấu vì chưa có cách chấm nào được duyệt."]}]},
  {slug:"gio-sinh-quan-trong-the-nao",group:"Lịch",title:"Giờ sinh quan trọng thế nào",about:"Lệch một canh giờ có thể thành một lá số khác.",
    tool:{href:"/",text:"Kiểm tra ngày giờ sinh"},near:["la-so-tu-vi-gom-nhung-gi","thang-nhuan"],parts:[
    {title:"Hai tiếng một canh",text:["Mỗi giờ địa chi dài hai tiếng, bắt đầu từ giờ Tý lúc 23 giờ. Cung Mệnh và nhiều sao đặt theo giờ này, nên sai một canh là nhiều sao đổi chỗ."]},
    {title:"Sinh từ 23 giờ đến nửa đêm",text:["Trang coi khoảng này thuộc ngày âm hôm sau. Một số người tính khác, vì vậy trang luôn báo rõ khi bạn rơi vào trường hợp này."]},
    {title:"Không nhớ giờ",text:["Hãy hỏi người thân hoặc xem giấy khai sinh. Trang không đoán giờ sinh thay bạn."]}]},
  {slug:"thang-nhuan",group:"Lịch",title:"Tháng nhuận và năm âm lịch",about:"Vì sao có năm mười ba tháng, và sinh tháng nhuận thì tính thế nào.",
    tool:{href:"/lich",text:"Mở lịch tháng"},near:["gio-sinh-quan-trong-the-nao","dai-van-tieu-han"],parts:[
    {title:"Vì sao có tháng nhuận",text:["Mười hai tháng âm ngắn hơn một năm dương khoảng mười một ngày. Cứ vài năm lịch thêm một tháng để mùa không bị lệch. Tháng thêm vào mang số của tháng ngay trước nó."]},
    {title:"Sinh tháng nhuận",text:["Trang đặt sao theo số của tháng nhuận đó. Các sách còn khác nhau ở điểm này, nên trang luôn ghi chú trên lá số."]},
    {title:"Đổi năm ở Tết",text:["Trong Tử Vi, năm đổi vào mồng một Tết. Bát Tự thì khác: năm đổi ở tiết Lập Xuân, thường là ngày 4 tháng 2 dương lịch. Người sinh giữa hai mốc này có năm khác nhau ở hai hệ."]}]},
];
export const findArticle=(slug:string)=>articles.find(item=>item.slug===slug);
export const fold=(value:string)=>value.normalize("NFD").replace(/\p{M}/gu,"").replace(/đ/gi,"d").toLowerCase().trim();
export const searchArticles=(words:string)=>{
  const wanted=fold(words).split(/\s+/).filter(Boolean);
  return articles.filter(item=>{
    const whole=fold([item.title,item.about,item.group,...item.parts.flatMap(part=>[part.title,...part.text])].join(" "));
    return wanted.every(word=>whole.includes(word));
  });
};
