"""初始化示例数据：学校、课程、讲义资料、知识点、题库、四套期末考试卷、演示账号。"""
import json
import os

from .auth import make_password
from .database import MATERIAL_DIR, get_conn
from .knowledge import build_course_knowledge

DEMO_USER = {
    "student_no": "2021115071",
    "password": "123456",
    "name": "李伟民",
    "college": "计算机与信息工程学院",
    "major": "物联网工程",
    "class_name": "2021级物联网工程1班",
    "phone": "",
}

SCHOOL = ("阜阳师范大学", "阜阳")

COURSES = [
    ("计算机基础", "CS101", "王老师", 3, "《大学计算机基础》（第4版）", "2026-2027学年第一学期"),
    ("C语言程序设计", "CS102", "刘老师", 4, "《C程序设计》（第五版）", "2026-2027学年第一学期"),
    ("大学英语（一）", "EN101", "陈老师", 3, "《新视野大学英语读写教程1》", "2026-2027学年第一学期"),
    ("思想道德与法治", "PE101", "赵老师", 3, "《思想道德与法治》（2023年版）", "2026-2027学年第一学期"),
]

MATERIAL_TEXTS = {
    "计算机基础": """第一章 计算机基础知识
冯·诺依曼体系结构是指将程序和数据一同存放在存储器中，由控制器按顺序自动取出并执行指令的计算机结构。
计算机病毒是指人为编制的、具有传染性和破坏性、能够自我复制并寄生于其他程序之中的一组指令或代码。
操作系统是指管理计算机硬件与软件资源、并为用户提供统一操作界面的系统软件。
进程是指程序在一个数据集合上的一次运行过程，是系统进行资源分配和独立调度的基本单位。
IPv4地址是指由32位二进制数组成、用于在互联网中唯一标识一台主机的逻辑地址。
第二章 数据的表示
存储容量是指计算机存储设备所能容纳的二进制信息总量，其基本单位是字节。
二进制是指以0和1两个数码表示数值、逢二进一的计数方法。
总线是指连接计算机各功能部件、用于传送数据和控制信号的一组公共信号线。
""",
    "C语言程序设计": """第一章 基础语法
标识符是指由字母、数字和下划线组成、且不能以数字开头、用来命名变量和函数的符号。
变量是指在程序运行过程中其值可以改变的量，使用之前必须先定义其数据类型。
表达式是指由运算符和操作数组成、具有确定值和类型的式子。
数据类型是指一组数据的取值范围以及允许在其上进行的操作的总称。
第二章 构造类型
数组是指一组类型相同、在内存中连续存放、通过下标访问的数据集合。
指针是指存放变量地址的变量，通过指针可以间接访问它所指向的内存单元。
字符串是指以字符数组形式存储、以空字符结尾的一串字符。
函数是指完成特定功能、可以被反复调用的程序模块。
第三章 流程控制
循环结构是指在给定条件成立时反复执行某段程序的流程控制结构。
""",
    "大学英语（一）": """Unit 1 Grammar
一般现在时是指表示经常性、习惯性动作或客观真理的时态，第三人称单数动词需要加-s或-es。
现在完成时是指表示过去发生但对现在仍有影响的动作或状态的时态，常与since和for连用。
被动语态是指主语是动作承受者时使用的语态，其基本结构为be加过去分词。
不定冠词是指a和an，用于泛指某一类人或事物的单数名词之前，其选择取决于后接单词开头的音素。
可数名词是指可以用数目计算、具有单数和复数形式的名词。
不可数名词是指不能直接用数目计算、一般没有复数形式的名词。
词性是指单词在句子中充当的成分类别，如名词、动词、形容词和副词。
Unit 2 Vocabulary
搭配是指某些词习惯上固定组合使用的语言现象，如look forward to后接动名词。
""",
    "思想道德与法治": """第一章 宪法与法治
宪法是指规定国家根本制度和根本任务、具有最高法律效力的国家根本法。
依法治国是指广大人民群众在党的领导下，依照宪法和法律规定管理国家事务、经济文化事业和社会事务的基本方略。
人民代表大会制度是指我国的根本政治制度，人民通过选举代表组成各级人民代表大会行使国家权力。
社会主义核心价值观是指富强民主文明和谐、自由平等公正法治、爱国敬业诚信友善三个层面的价值追求。
公民基本权利是指宪法赋予公民的、国家必须保障其实现的各种权利。
第二章 道德与法律
公民基本义务是指宪法规定的公民必须履行的责任，如维护国家统一、依法纳税、依法服兵役。
社会主义道德是指以集体主义为原则、以为人民服务为核心的社会道德体系。
""",
}


def Q(t, stem, answer, options=None, analysis="", score=5, difficulty="中等", knowledge=""):
    return {
        "type": t, "stem": stem, "answer": answer,
        "options": options or [], "analysis": analysis,
        "score": score, "difficulty": difficulty, "knowledge": knowledge,
    }


def A(*items):
    keys = "ABCDEFGH"
    return [{"key": keys[i], "text": t} for i, t in enumerate(items)]


PAPERS = [
    {
        "course": "计算机基础", "title": "A卷", "duration": 90,
        "description": "覆盖计算机体系结构、数制与编码、软硬件组成、网络基础与信息安全。",
        "questions": [
            Q("single", "冯·诺依曼体系结构计算机的核心思想是（ ）。", "A",
              A("存储程序和程序控制", "并行处理", "分布式计算", "云端存储"),
              "冯·诺依曼提出“存储程序”原理，程序和数据一样存放在存储器中，由控制器按顺序取出执行。",
              6, "简单", "计算机体系结构"),
            Q("single", "1 KB 等于（ ）字节。", "B",
              A("1000", "1024", "1024×1024", "512"),
              "计算机中 1 KB = 2^10 B = 1024 B；1 MB = 1024 KB。", 6, "简单", "存储单位"),
            Q("single", "IPv4 地址由（ ）位二进制数组成。", "B",
              A("16", "32", "64", "128"),
              "IPv4 地址长 32 位，通常写成点分十进制；IPv6 为 128 位。", 6, "简单", "计算机网络"),
            Q("single", "下列软件中属于系统软件的是（ ）。", "B",
              A("WPS Office", "Windows 10", "Photoshop", "微信"),
              "操作系统、编译程序、数据库管理系统属于系统软件；WPS、PS、微信属于应用软件。",
              6, "简单", "软件分类"),
            Q("single", "在计算机中，CPU 主要由运算器和（ ）组成。", "B",
              A("存储器", "控制器", "输入设备", "输出设备"),
              "CPU = 运算器（ALU）+ 控制器（CU）+ 寄存器组，控制器负责取指、译码、发出控制信号。",
              6, "中等", "硬件组成"),
            Q("multiple", "下列设备中属于输入设备的有（ ）。", "ABD",
              A("键盘", "鼠标", "打印机", "扫描仪", "显示器"),
              "打印机、显示器是输出设备；键盘、鼠标、扫描仪把外部信息送入计算机，属于输入设备。",
              10, "中等", "硬件组成"),
            Q("multiple", "关于计算机病毒，下列说法正确的有（ ）。", "ABCE",
              A("具有传染性", "具有潜伏性", "是一种人为编写的程序", "只能通过 U 盘传播", "会占用系统资源甚至破坏数据"),
              "病毒可通过网络下载、邮件附件、移动存储等多种途径传播，“只能通过 U 盘传播”错误。",
              10, "中等", "信息安全"),
            Q("judge", "计算机中的所有数据都是以二进制形式存储和处理的。", "T", None,
              "计算机内部采用二进制，因为二进制易于用电子器件的两种稳定状态表示，且运算规则简单。",
              5, "简单", "数制与编码"),
            Q("judge", "删除到回收站的文件一定能被完整恢复。", "F", None,
              "若文件被覆盖、磁盘损坏或回收站被清空，则可能无法恢复，不能保证一定恢复成功。",
              5, "简单", "操作系统"),
            Q("judge", "操作系统的主要功能是管理计算机的软硬件资源。", "T", None,
              "操作系统负责处理机管理、存储管理、设备管理、文件管理和用户接口。",
              5, "简单", "操作系统"),
            Q("fill", "计算机存储容量的基本单位是____。", "字节;B;Byte", None,
              "基本单位是字节（Byte），1 Byte = 8 bit。", 5, "简单", "存储单位"),
            Q("fill", "十进制数 13 转换成二进制数是____。", "1101", None,
              "13 = 8 + 4 + 1 = 2^3 + 2^2 + 2^0，故为 1101。", 5, "中等", "数制与编码"),
            Q("short", "简述计算机病毒的主要特征，并说明大学生日常使用电脑时应当采取的防范措施。",
              "传染性、潜伏性、破坏性、隐蔽性、可触发性、寄生性；安装杀毒软件并及时更新病毒库、及时安装系统补丁、不打开来路不明的链接和附件、不使用来历不明的U盘、重要数据定期备份、使用正版软件",
              None,
              "评分要点：特征答出 3 点以上得 12 分；防范措施答出 3 点以上得 13 分，能结合大学生实际酌情加分。",
              25, "中等", "信息安全"),
        ],
    },
    {
        "course": "C语言程序设计", "title": "A卷", "duration": 90,
        "description": "覆盖数据类型、运算符与表达式、流程控制、数组、函数与指针基础。",
        "questions": [
            Q("single", "下列选项中，合法的 C 语言标识符是（ ）。", "B",
              A("2sum", "_sum", "sum-1", "int"),
              "标识符只能由字母、数字、下划线组成，且不能以数字开头，不能使用关键字。",
              6, "简单", "标识符"),
            Q("single", "已知 int a = 5; 执行语句 a += a *= 2; 后，a 的值是（ ）。", "C",
              A("10", "15", "20", "25"),
              "复合赋值从右向左结合：a *= 2 得 a=10；再 a += 10，得 a=20。",
              6, "中等", "运算符"),
            Q("single", "若有定义 int a[5]; 则数组 a 合法下标的最大值是（ ）。", "A",
              A("4", "5", "6", "不确定"),
              "C 语言数组下标从 0 开始，长度为 5 的数组下标范围是 0~4。",
              6, "简单", "数组"),
            Q("single", "表达式 3/2 的值是（ ）。", "B",
              A("1.5", "1", "2", "0"),
              "两个操作数都是整型，执行整除，结果为 1；若要得到 1.5 需写成 3.0/2。",
              6, "中等", "运算符"),
            Q("single", "函数的返回类型为 void 表示（ ）。", "B",
              A("可以返回任意类型", "不返回任何值", "返回 0", "编译错误"),
              "void 表示无返回值，函数中可使用 return; 提前结束，但不能 return 值。",
              6, "简单", "函数"),
            Q("multiple", "下列属于 C 语言基本数据类型的有（ ）。", "ABCD",
              A("int", "char", "float", "double", "string"),
              "C 语言没有内置的 string 类型，字符串用字符数组或指针表示。",
              10, "中等", "数据类型"),
            Q("multiple", "关于指针，下列说法正确的有（ ）。", "ABCE",
              A("指针变量中存放的是地址", "指针可以指向数组元素", "指针变量使用前应先赋值", "任何指针都可以直接输出其指向的内容", "数组名可以看作指向首元素的指针"),
              "未初始化的野指针直接解引用是危险操作，D 错误。",
              10, "中等", "指针"),
            Q("judge", "在 C 语言中，数值 0 表示逻辑假，非 0 表示逻辑真。", "T", None,
              "关系运算和逻辑运算的结果为 1（真）或 0（假），条件判断中以非 0 为真。",
              5, "简单", "流程控制"),
            Q("judge", "do-while 循环的循环体至少会执行一次。", "T", None,
              "do-while 先执行循环体再判断条件，因此至少执行一次。",
              5, "简单", "流程控制"),
            Q("judge", "数组名可以被重新赋值，指向另一个地址。", "F", None,
              "数组名是地址常量，不能作为左值被修改。",
              5, "中等", "数组"),
            Q("fill", "语句 printf(\"%d\", 10 % 3); 的输出结果是____。", "1", None,
              "10 除以 3 商 3 余 1，% 为求余运算符。", 5, "简单", "运算符"),
            Q("fill", "求字符串长度的标准库函数是____。", "strlen", None,
              "strlen 返回字符串中第一个 '\\0' 之前的字符个数，需包含 <string.h>。",
              5, "简单", "字符串"),
            Q("short", "简述 C 语言中“值传递”和“地址传递”的区别，并各举一个典型应用场景。",
              "值传递、地址传递、形参是实参的副本、修改形参不影响实参、传递地址、通过指针修改实参、交换两个变量的值、数组名作参数",
              None,
              "评分要点：能说明值传递形参是副本、不影响实参（10 分）；说明地址传递通过指针可修改实参（10 分）；举例恰当（5 分）。",
              25, "中等", "函数与指针"),
        ],
    },
    {
        "course": "大学英语（一）", "title": "A卷", "duration": 90,
        "description": "覆盖基础语法、时态、词汇与写作表达。",
        "questions": [
            Q("single", "He ______ to school by bike every day.", "A",
              A("goes", "go", "going", "gone"),
              "主语 He 为第三人称单数，一般现在时动词加 -es。", 6, "简单", "一般现在时"),
            Q("single", "I have lived in Fuyang ______ 2015.", "B",
              A("for", "since", "from", "in"),
              "since 接时间点，for 接时间段，现在完成时常与二者连用。", 6, "中等", "现在完成时"),
            Q("single", "The meeting ______ tomorrow morning.", "A",
              A("will be held", "will hold", "is holding", "held"),
              "会议是被召开的，用一般将来时的被动语态 will be held。", 6, "中等", "被动语态"),
            Q("single", "The word \"abandon\" most probably means ______.", "A",
              A("放弃", "获得", "修理", "赞扬"),
              "abandon 意为“放弃、抛弃”，如 abandon the plan。", 6, "简单", "词汇"),
            Q("single", "There ______ a book and two pens on the desk.", "A",
              A("is", "are", "have", "has"),
              "there be 句型遵循就近原则，靠近的 a book 为单数，用 is。", 6, "中等", "主谓一致"),
            Q("multiple", "下列单词中属于形容词的有（ ）。", "ACD",
              A("happy", "quickly", "careful", "beautiful", "run"),
              "quickly 是副词，run 是动词，其余为形容词。", 10, "中等", "词性"),
            Q("multiple", "下列时间状语常用于现在完成时的有（ ）。", "ABCE",
              A("already", "yet", "since 2020", "yesterday", "so far"),
              "yesterday 是一般过去时的标志词，不能与现在完成时连用。", 10, "中等", "现在完成时"),
            Q("judge", "\"She don't like coffee.\" 这句话语法正确。", "F", None,
              "第三人称单数否定应为 doesn't，正确表达是 She doesn't like coffee.",
              5, "简单", "主谓一致"),
            Q("judge", "不定冠词 a/an 的选择取决于其后单词开头的音素。", "T", None,
              "以元音音素开头用 an，如 an hour；以辅音音素开头用 a，如 a university。",
              5, "中等", "冠词"),
            Q("judge", "\"information\" 是可数名词，可以说 an information。", "F", None,
              "information 为不可数名词，应说 a piece of information。",
              5, "简单", "名词"),
            Q("fill", "I'm looking forward to ______ (see) you again.", "seeing", None,
              "look forward to 中 to 是介词，后接动名词。", 5, "中等", "非谓语动词"),
            Q("fill", "写出动词 go 的过去式：______。", "went", None,
              "go 是不规则动词，过去式为 went，过去分词为 gone。", 5, "简单", "动词形式"),
            Q("short", "请用英语写一段简短的自我介绍，内容包括姓名、专业、兴趣爱好，不少于 30 个单词。",
              "name、major、hobby、student、university、I am、I like",
              None,
              "评分要点：内容完整（10 分）、语法基本正确（10 分）、字数与表达连贯（5 分）。",
              25, "中等", "写作"),
        ],
    },
    {
        "course": "思想道德与法治", "title": "A卷", "duration": 90,
        "description": "覆盖宪法与法律基础、社会主义核心价值观、公民权利与义务。",
        "questions": [
            Q("single", "我国现行宪法颁布于（ ）年。", "C",
              A("1954", "1978", "1982", "2018"),
              "现行宪法为 1982 年宪法，此后经过五次修正。", 6, "简单", "宪法"),
            Q("single", "社会主义核心价值观在国家层面的表述是（ ）。", "A",
              A("富强、民主、文明、和谐", "自由、平等、公正、法治", "爱国、敬业、诚信、友善", "富强、平等、文明、法治"),
              "国家层面：富强民主文明和谐；社会层面：自由平等公正法治；个人层面：爱国敬业诚信友善。",
              6, "简单", "核心价值观"),
            Q("single", "中国特色社会主义最本质的特征是（ ）。", "B",
              A("共同富裕", "中国共产党领导", "依法治国", "改革开放"),
              "《宪法》第一条规定：中国共产党领导是中国特色社会主义最本质的特征。",
              6, "中等", "宪法"),
            Q("single", "全面依法治国的总目标是（ ）。", "A",
              A("建设中国特色社会主义法治体系、建设社会主义法治国家", "严格执法", "全民守法", "提高立法质量"),
              "十八届四中全会提出全面依法治国的总目标。", 6, "中等", "依法治国"),
            Q("single", "我国的根本政治制度是（ ）。", "A",
              A("人民代表大会制度", "民族区域自治制度", "基层群众自治制度", "中国共产党领导的多党合作和政治协商制度"),
              "人民代表大会制度是我国的根本政治制度，其余三项为基本政治制度。",
              6, "中等", "政治制度"),
            Q("multiple", "社会主义核心价值观在社会层面的价值取向包括（ ）。", "ABCD",
              A("自由", "平等", "公正", "法治", "敬业"),
              "敬业属于个人层面的价值准则。", 10, "简单", "核心价值观"),
            Q("multiple", "下列属于我国公民基本义务的有（ ）。", "ABCD",
              A("维护国家统一和民族团结", "依法纳税", "受教育", "依法服兵役", "参加选举"),
              "参加选举属于公民的政治权利，不是义务。", 10, "中等", "权利义务"),
            Q("judge", "宪法是国家的根本法，具有最高的法律效力。", "T", None,
              "一切法律、行政法规、地方性法规都不得同宪法相抵触。", 5, "简单", "宪法"),
            Q("judge", "法律面前人人平等，任何组织和个人都没有超越宪法和法律的特权。", "T", None,
              "这是我国宪法的基本原则之一。", 5, "简单", "法治原则"),
            Q("judge", "道德与法律是两种互不相干的社会规范。", "F", None,
              "法律是成文的道德，道德是内心的法律，二者相互补充、相互支撑。",
              5, "简单", "道德与法律"),
            Q("fill", "我国现行宪法日是每年的____月4日。", "12", None,
              "2014 年起，将 12 月 4 日设立为国家宪法日。", 5, "简单", "宪法"),
            Q("fill", "全面依法治国必须坚持____治国和以德治国相结合。", "依法", None,
              "坚持依法治国和以德治国相结合是全面依法治国的重要原则。", 5, "中等", "依法治国"),
            Q("short", "结合自身实际，谈谈新时代大学生应当如何践行社会主义核心价值观。",
              "勤学、修德、明辨、笃实、爱国、敬业、诚信、友善、志愿服务、遵纪守法、从身边小事做起",
              None,
              "评分要点：能准确表述核心价值观三个层面（8 分）；结合学习、生活、志愿服务等实际（12 分）；语言有条理、有思考（5 分）。",
              25, "中等", "核心价值观"),
        ],
    },
]


def run():
    conn = get_conn()
    cur = conn.execute("SELECT COUNT(*) AS c FROM users")
    if cur.fetchone()["c"] > 0:
        conn.close()
        return

    pwd_hash, salt = make_password(DEMO_USER["password"])
    conn.execute(
        "INSERT INTO users(student_no,name,password_hash,salt,college,major,class_name,phone) VALUES(?,?,?,?,?,?,?,?)",
        (DEMO_USER["student_no"], DEMO_USER["name"], pwd_hash, salt,
         DEMO_USER["college"], DEMO_USER["major"], DEMO_USER["class_name"], DEMO_USER["phone"]),
    )

    school_id = conn.execute(
        "INSERT INTO schools(name, city) VALUES(?,?)", SCHOOL
    ).lastrowid

    course_ids = {}
    for name, code, teacher, credit, textbook, term in COURSES:
        cur = conn.execute(
            "INSERT INTO courses(name,code,teacher,credit,school_id,textbook,term) VALUES(?,?,?,?,?,?,?)",
            (name, code, teacher, credit, school_id, textbook, term),
        )
        course_ids[name] = cur.lastrowid

    for paper in PAPERS:
        cid = course_ids[paper["course"]]
        cur = conn.execute(
            "INSERT INTO question_banks(user_id,course_id,name,description) VALUES(?,?,?,?)",
            (1, cid, f"系统题库·{paper['course']}", "平台内置示例题库"),
        )
        bank_id = cur.lastrowid
        total = 0
        qids = []
        for q in paper["questions"]:
            cur = conn.execute(
                "INSERT INTO questions(bank_id,course_id,type,stem,options,answer,analysis,score,difficulty,knowledge,source) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (bank_id, cid, q["type"], q["stem"], json.dumps(q["options"], ensure_ascii=False),
                 q["answer"], q["analysis"], q["score"], q["difficulty"], q["knowledge"], "builtin"),
            )
            qids.append((cur.lastrowid, q["score"]))
            total += q["score"]

        cur = conn.execute(
            "INSERT INTO papers(course_id,title,description,duration_min,total_score,pass_score,status) "
            "VALUES(?,?,?,?,?,?,?)",
            (cid, f"{paper['course']} 期末考试（{paper['title']}）", paper["description"],
             paper["duration"], total, total * 0.6, "published"),
        )
        pid = cur.lastrowid
        for seq, (qid, score) in enumerate(qids, start=1):
            conn.execute(
                "INSERT INTO paper_questions(paper_id,question_id,seq,score) VALUES(?,?,?,?)",
                (pid, qid, seq, score),
            )

    # 讲义资料 → 知识点 → 自动出题 → 关联已有试题
    for name, cid in course_ids.items():
        text = MATERIAL_TEXTS.get(name, "")
        if not text:
            continue
        filename = f"{name}_第一讲_课程讲义.txt"
        path = os.path.join(MATERIAL_DIR, filename)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        mid = conn.execute(
            "INSERT INTO materials(user_id,school_id,course_id,filename,stored_name,file_path,file_type,"
            "size_bytes,chars,status) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (1, school_id, cid, filename, filename, path, "txt",
             len(text.encode("utf-8")), len(text), "parsed"),
        ).lastrowid
        kp_n, q_n = build_course_knowledge(conn, cid, mid, text)
        conn.execute("UPDATE materials SET knowledge_count=?, question_count=? WHERE id=?",
                     (kp_n, q_n, mid))

        kps = {r["name"]: r["id"] for r in conn.execute(
            "SELECT id, name FROM knowledge_points WHERE course_id = ?", (cid,))}
        rows = conn.execute(
            "SELECT id, knowledge FROM questions WHERE course_id = ? AND knowledge IS NOT NULL "
            "AND knowledge <> ''", (cid,)).fetchall()
        for r in rows:
            kid = kps.get(r["knowledge"])
            if not kid:
                kid = conn.execute(
                    "INSERT INTO knowledge_points(course_id,chapter,name,summary,definition,importance,"
                    "source_material_id) VALUES(?,?,?,?,?,?,?)",
                    (cid, "课程考点", r["knowledge"], f"{r['knowledge']}是本课程考试要求的核心考点。",
                     f"{r['knowledge']}是本课程的重要考点，需要掌握其概念与典型应用。", 3, mid),
                ).lastrowid
                kps[r["knowledge"]] = kid
            conn.execute("UPDATE questions SET knowledge_id = ? WHERE id = ?", (kid, r["id"]))

    conn.commit()
    conn.close()