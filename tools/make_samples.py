"""生成四个示例题库文件（txt / docx / xlsx / pptx），用于演示导入功能。

用法：python tools/make_samples.py
"""
import os

from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Pt

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "示例题库文件")
os.makedirs(BASE, exist_ok=True)

TXT_CONTENT = """1. 操作系统的五大功能包括处理机管理、存储管理和（ ）。【多选题】
A. 文件管理
B. 设备管理
C. 作业管理
D. 网络管理
答案：ABC
解析：操作系统的主要功能是处理机管理、存储管理、设备管理、文件管理和作业管理。
分值：10
知识点：操作系统功能

2. 进程和线程最本质的区别是（ ）。【单选题】
A. 线程是资源分配的基本单位
B. 进程是资源分配的基本单位，线程是CPU调度的基本单位
C. 线程一定比进程运行得慢
D. 进程不能并发执行
答案：B
解析：进程拥有独立的地址空间，是资源分配的基本单位；线程共享进程资源，是调度的基本单位。
分值：6
知识点：进程与线程

3. 在页式存储管理中，页表的作用是（ ）。【单选题】
A. 记录进程的优先级
B. 实现逻辑地址到物理地址的转换
C. 记录文件的属主
D. 保存中断向量
答案：B
解析：页表存放页号到物理块号的映射，用于地址变换。
分值：6
知识点：内存管理

4. 下列属于死锁产生的必要条件的有（ ）。【多选题】
A. 互斥条件
B. 请求并保持条件
C. 不可剥夺条件
D. 循环等待条件
答案：ABCD
解析：四个条件同时满足才可能发生死锁，破坏其中任一条件即可预防死锁。
分值：10
知识点：死锁

5. 银行家算法用于死锁的避免。答案：对
解析：银行家算法通过判断系统是否处于安全状态来决定是否分配资源，属于死锁避免策略。
分值：5
知识点：死锁

6. 虚拟内存的最大容量由计算机的地址结构决定。答案：对
解析：虚拟内存容量受地址位数限制，同时受外存容量影响。
分值：5
知识点：内存管理

7. 文件系统中，用于记录文件物理位置的数据结构是____。答案：索引结点;inode;FCB
解析：索引结点（inode）保存文件的属性和数据块地址。
分值：5
知识点：文件系统

8. 简述进程调度中先来先服务（FCFS）和短作业优先（SJF）两种算法的优缺点。答案：FCFS实现简单、公平，但平均等待时间长，对短作业不利，可能出现护航效应；SJF平均等待时间最短，但需要预知运行时间，长作业可能饥饿。解析：评分要点：FCFS优缺点各5分，SJF优缺点各7分，能举例说明加3分。分值：25
知识点：进程调度
"""

XLSX_ROWS = [
    ["题型", "题干", "选项A", "选项B", "选项C", "选项D", "答案", "解析", "分值", "知识点"],
    ["单选题", "TCP/IP 协议中，负责提供可靠的、面向连接服务的协议是（ ）。", "IP", "TCP", "UDP", "ARP", "B",
     "TCP 提供面向连接、可靠传输；UDP 无连接、不可靠。", 6, "传输层协议"],
    ["单选题", "IPv4 地址 192.168.1.1 属于（ ）地址。", "A类", "B类", "C类", "D类", "C",
     "192~223 开头为 C 类地址，默认子网掩码 255.255.255.0。", 6, "IP地址分类"],
    ["单选题", "HTTP 默认使用的端口号是（ ）。", "21", "25", "80", "443", "C",
     "HTTP 默认 80 端口，HTTPS 默认 443 端口。", 6, "应用层协议"],
    ["多选题", "下列属于网络拓扑结构的有（ ）。", "总线型", "星型", "环型", "关系型", "ABC",
     "关系型是数据库模型，不是网络拓扑。", 10, "网络拓扑"],
    ["判断题", "交换机工作在 OSI 模型的数据链路层。", "", "", "", "", "对",
     "交换机根据 MAC 地址转发数据帧，属于数据链路层设备。", 5, "网络设备"],
    ["填空题", "域名 www.fynu.edu.cn 中，顶级域名是____。", "", "", "", "", "cn",
     "域名从右向左级别降低，cn 为顶级域名。", 5, "域名系统"],
    ["简答题", "简述 TCP 三次握手的过程。", "", "", "", "",
     "第一次客户端发送SYN，第二次服务器回复SYN+ACK，第三次客户端发送ACK，连接建立",
     "评分要点：三次握手顺序正确15分，能说明每次报文作用10分。", 25, "传输层协议"],
]

PPTX_SLIDES = [
    """1. 在数据结构中，栈的特点是（ ）。【单选题】
A. 先进先出
B. 先进后出
C. 随机存取
D. 双端插入
答案：B
解析：栈只能在栈顶插入和删除，遵循后进先出原则。
分值：6
知识点：栈""",
    """2. 下列排序算法中，平均时间复杂度为 O(nlogn) 的有（ ）。【多选题】
A. 快速排序
B. 归并排序
C. 冒泡排序
D. 堆排序
答案：ABD
解析：冒泡排序平均复杂度为 O(n²)。
分值：10
知识点：排序算法""",
    """3. 二叉搜索树的中序遍历结果一定是有序序列。答案：对
解析：中序遍历按左-根-右访问，二叉搜索树满足左小右大，因此结果递增有序。
分值：5
知识点：二叉树""",
    """4. 简述顺序表和链表的区别及适用场景。答案：顺序表支持随机访问、存储密度高，但插入删除需要移动元素；链表插入删除方便，但不支持随机访问，需要额外指针空间。解析：评分要点：存储方式5分，访问效率5分，插入删除5分，适用场景10分。分值：25
知识点：线性表""",
]

DOCX_LINES = [
    "1. 数据库系统中，保证事务正确执行的四个特性是（ ）。【多选题】",
    "A. 原子性",
    "B. 一致性",
    "C. 隔离性",
    "D. 持久性",
    "答案：ABCD",
    "解析：事务的 ACID 特性分别为原子性、一致性、隔离性和持久性。",
    "分值：10",
    "知识点：事务",
    "",
    "2. SQL 中用于去除查询结果重复行的关键字是（ ）。【单选题】",
    "A. DISTINCT",
    "B. UNIQUE",
    "C. GROUP",
    "D. ORDER",
    "答案：A",
    "解析：SELECT DISTINCT 用于去重；UNIQUE 是约束，不是查询关键字。",
    "分值：6",
    "知识点：SQL查询",
    "",
    "3. 主键的值可以为 NULL。答案：错",
    "解析：主键必须唯一且非空。",
    "分值：5",
    "知识点：约束",
    "",
    "4. 在关系数据库中，用于唯一标识一条记录的属性或属性组称为____。答案：主键;主码",
    "解析：主键（主码）能唯一确定表中的一行。",
    "分值：5",
    "知识点：关系模型",
    "",
    "5. 简述数据库索引的作用以及过多索引带来的问题。答案：索引可以加快查询速度，减少排序和分组开销；但索引占用存储空间，增删改数据时需要维护索引，会降低写入性能。解析：评分要点：作用12分，问题10分，能结合场景说明加3分。分值：25",
    "知识点：索引",
]


def make_txt():
    path = os.path.join(BASE, "示例题库_操作系统.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(TXT_CONTENT)
    return path


def make_docx():
    doc = Document()
    doc.add_heading("数据库原理 期末复习题库", level=1)
    for line in DOCX_LINES:
        doc.add_paragraph(line)
    path = os.path.join(BASE, "示例题库_数据库原理.docx")
    doc.save(path)
    return path


def make_xlsx():
    wb = Workbook()
    ws = wb.active
    ws.title = "计算机网络题库"
    for row in XLSX_ROWS:
        ws.append(row)
    for col, width in zip("ABCDEFGHIJ", (10, 46, 16, 16, 16, 16, 8, 40, 8, 16)):
        ws.column_dimensions[col].width = width
    path = os.path.join(BASE, "示例题库_计算机网络.xlsx")
    wb.save(path)
    return path


def make_pptx():
    prs = Presentation()
    blank = prs.slide_layouts[6]
    for text in PPTX_SLIDES:
        slide = prs.slides.add_slide(blank)
        box = slide.shapes.add_textbox(Pt(40), Pt(40), Pt(640), Pt(420))
        tf = box.text_frame
        tf.word_wrap = True
        lines = text.split("\n")
        tf.text = lines[0]
        for line in lines[1:]:
            p = tf.add_paragraph()
            p.text = line
    path = os.path.join(BASE, "示例题库_数据结构.pptx")
    prs.save(path)
    return path


if __name__ == "__main__":
    for fn in (make_txt, make_docx, make_xlsx, make_pptx):
        print("生成", fn())