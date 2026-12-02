// ============================================================================
// 0. القيود (Constraints)
// ============================================================================
CREATE CONSTRAINT unique_dept_code IF NOT EXISTS FOR (d:Department) REQUIRE d.code IS UNIQUE;
CREATE CONSTRAINT unique_req_id    IF NOT EXISTS FOR (r:Requirement) REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT unique_course    IF NOT EXISTS FOR (c:Course) REQUIRE c.code IS UNIQUE;
CREATE CONSTRAINT unique_topic_id  IF NOT EXISTS FOR (t:Topic) REQUIRE t.id IS UNIQUE;
CREATE CONSTRAINT unique_res_id    IF NOT EXISTS FOR (res:Resource) REQUIRE res.id IS UNIQUE;

// ============================================================================
// 1. الأقسام العلمية (4 أقسام فقط)
// ============================================================================
UNWIND [
  {code: 'CS', name_en: 'Computer Science',        name_ar: 'علوم الحاسب'},
  {code: 'IS', name_en: 'Information Systems',     name_ar: 'نظم المعلومات'},
  {code: 'IT', name_en: 'Information Technology',  name_ar: 'تكنولوجيا المعلومات'},
  {code: 'AI', name_en: 'Artificial Intelligence', name_ar: 'الذكاء الاصطناعي'}
] AS d
MERGE (dept:Department {code: d.code})
SET dept.name_en = d.name_en,
    dept.name_ar = d.name_ar,
    dept.total_graduation_credits = 144;

// ============================================================================
// 2. متطلبات التخرج وربطها بالأقسام (Department -[:HAS_REQUIREMENT]-> Requirement)
// ============================================================================
UNWIND [
  {id: 'REQ_GEN', name_ar: 'متطلبات عامة',   name_en: 'General Requirements', total: 12, mand: 6,  elec: 6},
  {id: 'REQ_COL', name_ar: 'متطلبات الكلية', name_en: 'College Requirements', total: 72, mand: 63, elec: 9}
] AS req
MERGE (r:Requirement {id: req.id})
SET r.name_ar = req.name_ar, r.name_en = req.name_en,
    r.total_credits = req.total, r.mandatory_credits = req.mand, r.elective_credits = req.elec
WITH r
MATCH (d:Department)
MERGE (d)-[:HAS_REQUIREMENT]->(r);

UNWIND [
  {dept: 'CS', id: 'REQ_MAJ_CS', name_ar: 'متطلبات تخصص علوم الحاسب',         name_en: 'CS Major Requirements', total: 60, mand: 48, elec: 12},
  {dept: 'IS', id: 'REQ_MAJ_IS', name_ar: 'متطلبات تخصص نظم المعلومات',       name_en: 'IS Major Requirements', total: 60, mand: 48, elec: 12},
  {dept: 'IT', id: 'REQ_MAJ_IT', name_ar: 'متطلبات تخصص تكنولوجيا المعلومات', name_en: 'IT Major Requirements', total: 60, mand: 48, elec: 12},
  {dept: 'AI', id: 'REQ_MAJ_AI', name_ar: 'متطلبات تخصص الذكاء الاصطناعي',    name_en: 'AI Major Requirements', total: 60, mand: 48, elec: 12}
] AS maj
MATCH (d:Department {code: maj.dept})
MERGE (r:Requirement {id: maj.id})
SET r.name_ar = maj.name_ar, r.name_en = maj.name_en,
    r.total_credits = maj.total, r.mandatory_credits = maj.mand, r.elective_credits = maj.elec
MERGE (d)-[:HAS_REQUIREMENT]->(r);

// ============================================================================
// 3. المقررات الدراسية (إجمالي 144 ساعة لكل قسم)
// ============================================================================
UNWIND [
  // --- المتطلبات العامة: 12 ساعة (6 إجباري + 6 اختياري) ---
  {code: 'HU 111', en: 'English I',                   ar: 'لغة إنجليزية - 1',           lvl: 1, cr: 2, req: 'REQ_GEN', type: 'Mandatory'},
  {code: 'HU 112', en: 'English II',                  ar: 'لغة إنجليزية - 2',           lvl: 1, cr: 2, req: 'REQ_GEN', type: 'Mandatory'},
  {code: 'HU 313', en: 'Human Rights',                ar: 'حقوق الإنسان ومكافحة الفساد', lvl: 3, cr: 2, req: 'REQ_GEN', type: 'Mandatory'},
  {code: 'HU 121', en: 'Fundamentals of Economics',   ar: 'مبادئ الاقتصاد',             lvl: 1, cr: 3, req: 'REQ_GEN', type: 'Elective'},
  {code: 'HU 331', en: 'Communication Skills',        ar: 'مهارات التفاوض والاتصال',     lvl: 3, cr: 3, req: 'REQ_GEN', type: 'Elective'},

  // --- متطلبات الكلية: 72 ساعة (63 إجباري + 9 اختياري) ---
  {code: 'MA 111', en: 'Mathematics I',               ar: 'رياضيات - 1',               lvl: 1, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'MA 112', en: 'Discrete Mathematics',        ar: 'تراكيب محددة',              lvl: 1, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'MA 113', en: 'Mathematics II',              ar: 'رياضيات - 2',               lvl: 1, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'MA 214', en: 'Linear Algebra',              ar: 'الجبر الخطي',               lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'ST 121', en: 'Probability & Statistics I',  ar: 'إحصاء واحتمالات - 1',       lvl: 1, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'PH 111', en: 'Physics',                     ar: 'فيزياء',                    lvl: 1, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'IT 111', en: 'Electronics',                 ar: 'إلكترونيات',                lvl: 1, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'CS 111', en: 'Intro to Computers',          ar: 'مقدمة في الحاسبات',         lvl: 1, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'CS 112', en: 'Programming I',               ar: 'برمجة الحاسب - 1',          lvl: 1, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'CS 213', en: 'Programming II (OOP)',        ar: 'برمجة الحاسبات - 2',         lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'CS 214', en: 'Data Structures',             ar: 'هياكل البيانات',            lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'CS 215', en: 'File Organization',           ar: 'تنظيم الملفات',             lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'CS 221', en: 'Logic Design',                ar: 'تصميم منطقي',               lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'CS 241', en: 'Operating Systems I',         ar: 'نظم التشغيل - 1',           lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'CS 251', en: 'Software Engineering I',      ar: 'هندسة البرمجيات - 1',       lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'CS 252', en: 'Web Technology',              ar: 'تكنولوجيا الويب',           lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'IT 221', en: 'Data Communication',          ar: 'تراسل البيانات',            lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'IT 222', en: 'Computer Networks I',         ar: 'شبكات الحاسب - 1',          lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'IS 211', en: 'Database Systems I',          ar: 'نظم قواعد البيانات - 1',     lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'IS 231', en: 'Fundamentals of IS',          ar: 'أساسيات نظم المعلومات',     lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'IS 240', en: 'Operations Research',         ar: 'بحوث العمليات',             lvl: 2, cr: 3, req: 'REQ_COL', type: 'Mandatory'},
  {code: 'ST 122', en: 'Probability & Statistics II', ar: 'إحصاء واحتمالات - 2',       lvl: 2, cr: 3, req: 'REQ_COL', type: 'Elective'},
  {code: 'MA 215', en: 'Numerical Analysis',          ar: 'التحليل العددي',            lvl: 2, cr: 3, req: 'REQ_COL', type: 'Elective'},
  {code: 'HU 222', en: 'Professional Ethics',         ar: 'أخلاقيات المهنة',           lvl: 2, cr: 3, req: 'REQ_COL', type: 'Elective'},

  // --- تخصص علوم الحاسب (CS): 60 ساعة (48 إجباري + 12 اختياري) ---
  {code: 'CS 313', en: 'Concepts of Prog. Languages', ar: 'مفاهيم لغات البرمجة',       lvl: 3, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 316', en: 'Algorithms',                  ar: 'تحليل وتصميم خوارزميات',    lvl: 3, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 317', en: 'Theory of Computation',       ar: 'نظرية الحوسبة',             lvl: 3, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 318', en: 'Computer Graphics',           ar: 'الرسم بالحاسب',             lvl: 3, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 322', en: 'Computer Organization',       ar: 'تنظيم الحاسبات',            lvl: 3, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 342', en: 'Operating Systems II',        ar: 'نظم التشغيل - 2',           lvl: 3, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 352', en: 'Software Engineering II',     ar: 'هندسة البرمجيات - 2',       lvl: 3, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 419', en: 'Compilers',                   ar: 'المترجمات',                 lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 443', en: 'Distributed Systems',         ar: 'النظم الموزعة',             lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 444', en: 'Parallel Processing',         ar: 'المعالجة المتوازية',        lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 453', en: 'Software Architecture',       ar: 'معمارية البرمجيات',         lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 462', en: 'Machine Learning Basics',     ar: 'أساسيات تعلم الآلة',        lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 471', en: 'Information Security',        ar: 'أمن المعلومات',             lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 481', en: 'Cloud Computing',             ar: 'الحوسبة السحابية',          lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 498', en: 'Graduation Project (CS)',     ar: 'مشروع تخرج علوم الحاسب',    lvl: 4, cr: 6, req: 'REQ_MAJ_CS', type: 'Mandatory'},
  {code: 'CS 411', en: 'Game Development',            ar: 'تطوير الألعاب',             lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Elective'},
  {code: 'CS 421', en: 'Embedded Systems',            ar: 'الأنظمة المدمجة',           lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Elective'},
  {code: 'CS 431', en: 'Mobile App Development',      ar: 'تطوير تطبيقات الموبايل',    lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Elective'},
  {code: 'CS 491', en: 'Selected Topics in CS',       ar: 'موضوعات مختارة في CS',      lvl: 4, cr: 3, req: 'REQ_MAJ_CS', type: 'Elective'},

  // --- تخصص نظم المعلومات (IS): 60 ساعة (48 إجباري + 12 اختياري) ---
  {code: 'IS 312', en: 'Database Systems II',         ar: 'نظم قواعد البيانات - 2',     lvl: 3, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 332', en: 'Management Info Systems',     ar: 'نظم المعلومات الإدارية',    lvl: 3, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 333', en: 'E-Commerce Systems',          ar: 'نظم التجارة الإلكترونية',   lvl: 3, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 341', en: 'Decision Support Systems',    ar: 'نظم دعم القرار',            lvl: 3, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 351', en: 'Systems Analysis & Design I', ar: 'تحليل وتصميم نظم 1',        lvl: 3, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 352', en: 'Systems Analysis & Design II',ar: 'تحليل وتصميم نظم 2',        lvl: 3, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 361', en: 'Data Warehousing',            ar: 'مستودعات البيانات',         lvl: 3, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 421', en: 'Data Mining',                 ar: 'التنقيب في البيانات',       lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 422', en: 'Big Data Analytics',          ar: 'تحليل البيانات الضخمة',     lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 434', en: 'Enterprise Resource Planning',ar: 'تخطيط موارد المؤسسات ERP',  lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 442', en: 'Business Intelligence',       ar: 'ذكاء الأعمال',              lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 453', en: 'IS Project Management',       ar: 'إدارة مشروعات النظم',       lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 462', en: 'Information Retrieval',       ar: 'استرجاع المعلومات',         lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 471', en: 'IS Security & Audit',         ar: 'أمن وتدقيق نظم المعلومات',  lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 498', en: 'Graduation Project (IS)',     ar: 'مشروع تخرج نظم المعلومات',  lvl: 4, cr: 6, req: 'REQ_MAJ_IS', type: 'Mandatory'},
  {code: 'IS 413', en: 'Geographic Info Systems',     ar: 'نظم المعلومات الجغرافية',   lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Elective'},
  {code: 'IS 423', en: 'Knowledge Management',        ar: 'إدارة المعرفة',             lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Elective'},
  {code: 'IS 435', en: 'Healthcare Info Systems',     ar: 'نظم المعلومات الصحية',      lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Elective'},
  {code: 'IS 491', en: 'Selected Topics in IS',       ar: 'موضوعات مختارة في IS',      lvl: 4, cr: 3, req: 'REQ_MAJ_IS', type: 'Elective'},

  // --- تخصص تكنولوجيا المعلومات (IT): 60 ساعة (48 إجباري + 12 اختياري) ---
  {code: 'IT 311', en: 'Computer Architecture',       ar: 'عمارة الحاسبات',            lvl: 3, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 312', en: 'Microprocessors',             ar: 'المعالجات الدقيقة',         lvl: 3, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 323', en: 'Computer Networks II',        ar: 'شبكات الحاسب - 2',          lvl: 3, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 324', en: 'Wireless & Mobile Networks',  ar: 'الشبكات اللاسلكية',         lvl: 3, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 331', en: 'Digital Signal Processing',   ar: 'معالجة الإشارات الرقمية',   lvl: 3, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 341', en: 'Multimedia Systems',          ar: 'نظم الوسائط المتعددة',      lvl: 3, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 342', en: 'Image Processing',            ar: 'معالجة الصور',              lvl: 3, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 423', en: 'Networks Security',           ar: 'تأمين الشبكات',             lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 425', en: 'Network Management',          ar: 'إدارة الشبكات',             lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 426', en: 'Internet of Things (IoT)',    ar: 'إنترنت الأشياء',            lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 432', en: 'Pattern Recognition',         ar: 'تمييز الأنماط',             lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 443', en: 'Virtual Reality',             ar: 'الواقع الافتراضي',          lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 444', en: 'Computer Vision',             ar: 'الرؤية بالحاسب',            lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 451', en: 'Cloud Infrastructure',        ar: 'البنية التحتية السحابية',   lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 498', en: 'Graduation Project (IT)',     ar: 'مشروع تخرج تكنولوجيا المعلومات', lvl: 4, cr: 6, req: 'REQ_MAJ_IT', type: 'Mandatory'},
  {code: 'IT 413', en: 'Robotics Systems',            ar: 'نظم الروبوتات',             lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Elective'},
  {code: 'IT 427', en: 'Optical Networks',            ar: 'الشبكات الضوئية',           lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Elective'},
  {code: 'IT 445', en: 'Speech Processing',           ar: 'معالجة الكلام',             lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Elective'},
  {code: 'IT 491', en: 'Selected Topics in IT',       ar: 'موضوعات مختارة في IT',      lvl: 4, cr: 3, req: 'REQ_MAJ_IT', type: 'Elective'},

  // --- تخصص الذكاء الاصطناعي (AI): 60 ساعة (48 إجباري + 12 اختياري) ---
  {code: 'AI 310', en: 'Artificial Intelligence',     ar: 'الذكاء الاصطناعي',          lvl: 3, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 320', en: 'Convex Optimization Theory',  ar: 'نظرية التحسين المحدبة',     lvl: 3, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 330', en: 'Machine Learning',            ar: 'تعلم الآلة',                lvl: 3, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 335', en: 'Neural Networks & Deep Learning', ar: 'الشبكات العصبية والتعلم العميق', lvl: 3, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 340', en: 'Knowledge Representation',    ar: 'تمثيل المعرفة والاستدلال',  lvl: 3, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 350', en: 'Automated Planning & Search', ar: 'التخطيط الآلي والبحث',      lvl: 3, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 360', en: 'Natural Language Processing', ar: 'معالجة اللغات الطبيعية',    lvl: 3, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 370', en: 'Advanced Machine Learning',   ar: 'تعلم الآلة المتقدم',        lvl: 3, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 410', en: 'Reinforcement Learning',      ar: 'التعلم المعزز',             lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 420', en: 'Deep Computer Vision',        ar: 'الرؤية الحاسوبية العميقة',  lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 430', en: 'Generative AI & LLMs',        ar: 'الذكاء التوليدي والنماذج اللغوية', lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 440', en: 'Multi-Agent Systems',         ar: 'نظم الوكلاء المتعددين',     lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 450', en: 'MLOps & AI Deployment',       ar: 'نشر وتشغيل نماذج AI',       lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 460', en: 'AI Ethics & Explainability',  ar: 'أخلاقيات وتفسير AI',        lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 498', en: 'Graduation Project (AI)',     ar: 'مشروع تخرج الذكاء الاصطناعي', lvl: 4, cr: 6, req: 'REQ_MAJ_AI', type: 'Mandatory'},
  {code: 'AI 471', en: 'Autonomous Robotics',         ar: 'الروبوتات الذاتية',         lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Elective'},
  {code: 'AI 472', en: 'AI in Healthcare',            ar: 'الذكاء الاصطناعي الطبي',    lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Elective'},
  {code: 'AI 473', en: 'Speech & Audio Processing',   ar: 'معالجة الصوت والكلام',      lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Elective'},
  {code: 'AI 491', en: 'Selected Topics in AI',       ar: 'موضوعات مختارة في AI',      lvl: 4, cr: 3, req: 'REQ_MAJ_AI', type: 'Elective'}
] AS row
MERGE (c:Course {code: row.code})
SET c.name_en = row.en, c.name_ar = row.ar, c.level = row.lvl, c.credits = row.cr, c.course_type = row.type
WITH c, row
MATCH (r:Requirement {id: row.req})
MERGE (r)-[:INCLUDES]->(c);

// ============================================================================
// 4. المتطلبات السابقة (Course -[:HAS_PREREQUISITE]-> Course)
// ============================================================================
UNWIND [
  {course: 'HU 112', prereq: 'HU 111'},
  {course: 'MA 113', prereq: 'MA 111'},
  {course: 'CS 112', prereq: 'CS 111'},
  {course: 'CS 213', prereq: 'CS 112'},
  {course: 'CS 214', prereq: 'CS 112'},
  {course: 'CS 316', prereq: 'CS 214'},
  {course: 'CS 342', prereq: 'CS 241'},
  {course: 'CS 352', prereq: 'CS 251'},
  {course: 'CS 419', prereq: 'CS 317'},
  {course: 'IT 222', prereq: 'IT 221'},
  {course: 'IT 311', prereq: 'CS 221'},
  {course: 'IT 312', prereq: 'CS 221'},
  {course: 'IT 323', prereq: 'IT 222'},
  {course: 'IT 423', prereq: 'IT 222'},
  {course: 'IT 444', prereq: 'IT 342'},
  {course: 'IS 312', prereq: 'IS 211'},
  {course: 'IS 352', prereq: 'IS 351'},
  {course: 'IS 361', prereq: 'IS 312'},
  {course: 'IS 421', prereq: 'IS 312'},
  {course: 'IS 442', prereq: 'IS 361'},
  {course: 'AI 310', prereq: 'CS 214'},
  {course: 'AI 330', prereq: 'CS 214'},
  {course: 'AI 330', prereq: 'ST 121'},
  {course: 'AI 335', prereq: 'AI 330'},
  {course: 'AI 360', prereq: 'AI 335'},
  {course: 'AI 370', prereq: 'AI 330'},
  {course: 'AI 370', prereq: 'AI 320'},
  {course: 'AI 430', prereq: 'AI 360'}
] AS rel
MATCH (c:Course {code: rel.course})
MATCH (pre:Course {code: rel.prereq})
MERGE (c)-[:HAS_PREREQUISITE]->(pre);

// ============================================================================
// 5. المواضيع والمصادر (Course -[:COVERS_TOPIC]-> Topic -[:HAS_RESOURCE]-> Resource)
// ============================================================================
UNWIND [
  {course: 'CS 112', tid: 'T_PROG',       tname: 'Programming Fundamentals',       diff: 'Foundational', rid: 'R_PROG_01', rtitle: 'CS50x: Intro to Computer Science',      rtype: 'Course',      url: 'https://cs50.harvard.edu/x/'},
  {course: 'CS 213', tid: 'T_OOP',        tname: 'Object-Oriented Programming',    diff: 'Foundational', rid: 'R_OOP_01',  rtitle: 'Refactoring Guru: OOP & Design',        rtype: 'Article',     url: 'https://refactoring.guru/'},
  {course: 'CS 214', tid: 'T_ALGO_TREE',  tname: 'Trees, Graphs & Heaps',          diff: 'Intermediate', rid: 'R_DS_01',   rtitle: 'VisuAlgo: Interactive Trees & Graphs',  rtype: 'Interactive', url: 'https://visualgo.net/en/bst'},
  {course: 'CS 241', tid: 'T_OS',         tname: 'Processes, Threads & Memory',    diff: 'Intermediate', rid: 'R_OS_01',   rtitle: 'Operating Systems: Three Easy Pieces',  rtype: 'Book',        url: 'https://pages.cs.wisc.edu/~remzi/OSTEP/'},
  {course: 'CS 316', tid: 'T_COMPLEXITY', tname: 'Big-O & Dynamic Programming',    diff: 'Intermediate', rid: 'R_ALGO_01', rtitle: 'MIT 6.006: Intro to Algorithms',        rtype: 'Video',       url: 'https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/'},
  {course: 'IS 211', tid: 'T_SQL',        tname: 'Relational Model & SQL',         diff: 'Foundational', rid: 'R_SQL_01',  rtitle: 'SQLBolt: Interactive SQL Lessons',      rtype: 'Interactive', url: 'https://sqlbolt.com/'},
  {course: 'IS 312', tid: 'T_DB_ADV',     tname: 'Indexing & Transactions',        diff: 'Intermediate', rid: 'R_DB_02',   rtitle: 'CMU Intro to Database Systems',         rtype: 'Video',       url: 'https://15445.courses.cs.cmu.edu/'},
  {course: 'IT 222', tid: 'T_NET',        tname: 'TCP/IP & Routing Protocols',     diff: 'Intermediate', rid: 'R_NET_01',  rtitle: 'Computer Networking: Top-Down Approach',rtype: 'Course',      url: 'https://gaia.cs.umass.edu/kurose_ross/'},
  {course: 'IT 423', tid: 'T_SEC',        tname: 'Cryptography & Network Security',diff: 'Advanced',     rid: 'R_SEC_01',  rtitle: 'Crypto101: Introductory Crypto',        rtype: 'Book',        url: 'https://www.crypto101.io/'},
  {course: 'ST 121', tid: 'T_PROB',       tname: 'Probability & Bayes Theorem',    diff: 'Foundational', rid: 'R_STAT_01', rtitle: 'StatQuest: Probability & Bayes',        rtype: 'Video',       url: 'https://statquest.org/video-index/'},
  {course: 'AI 320', tid: 'T_OPT',        tname: 'Gradient Descent & Convex Sets', diff: 'Advanced',     rid: 'R_OPT_01',  rtitle: 'Boyd & Vandenberghe: Convex Optimization', rtype: 'Book',     url: 'https://web.stanford.edu/~boyd/cvxbook/'},
  {course: 'AI 330', tid: 'T_REG',        tname: 'Linear & Logistic Regression',   diff: 'Intermediate', rid: 'R_ML_01',   rtitle: 'Hands-On ML: Training Linear Models',   rtype: 'Book',        url: 'https://www.oreilly.com/library/view/hands-on-machine-learning/9781098125967/'},
  {course: 'AI 335', tid: 'T_BACKPROP',   tname: 'Backpropagation & Neural Nets',  diff: 'Advanced',     rid: 'R_DL_01',   rtitle: '3Blue1Brown: Neural Networks',          rtype: 'Video',       url: 'https://www.3blue1brown.com/topics/neural-networks'},
  {course: 'AI 360', tid: 'T_EMBED',      tname: 'Word Embeddings & Transformers', diff: 'Advanced',     rid: 'R_NLP_01',  rtitle: 'Stanford CS224N: NLP with Deep Learning',rtype: 'Course',     url: 'https://web.stanford.edu/class/cs224n/'}
] AS item
MATCH (c:Course {code: item.course})
MERGE (t:Topic {id: item.tid})
SET t.name = item.tname, t.difficulty = item.diff
MERGE (c)-[:COVERS_TOPIC]->(t)
MERGE (res:Resource {id: item.rid})
SET res.title = item.rtitle, res.type = item.rtype, res.url = item.url
MERGE (t)-[:HAS_RESOURCE]->(res);