"""
香港大学选课系统 - 高并发防崩溃
"""
import os
import time
import threading
from flask import Flask, render_template, request, jsonify, session
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'hku-course-select-2026'

# 课程数据
COURSES = {
    "CS101": {"name": "Introduction to Computer Science", "professor": "Dr. Smith", "credits": 3, "total": 80, "enrolled": 0, "waitlist": 0},
    "CS201": {"name": "Data Structures and Algorithms", "professor": "Dr. Johnson", "credits": 3, "total": 60, "enrolled": 0, "waitlist": 0},
    "CS301": {"name": "Machine Learning", "professor": "Dr. Lee", "credits": 4, "total": 40, "enrolled": 0, "waitlist": 0},
    "MATH101": {"name": "Calculus I", "professor": "Prof. Wang", "credits": 4, "total": 100, "enrolled": 0, "waitlist": 0},
    "MATH201": {"name": "Linear Algebra", "professor": "Prof. Chen", "credits": 3, "total": 70, "enrolled": 0, "waitlist": 0},
    "ENG101": {"name": "Academic English", "professor": "Dr. Brown", "credits": 2, "total": 50, "enrolled": 0, "waitlist": 0},
}

# 学生已选课程
STUDENT_COURSES = {}

# 选课请求队列
ENROLL_QUEUE = []
QUEUE_COUNTER = 1

# 简单的线程锁
course_locks = {}

class EnrollmentProcessor:
    """选课处理器"""
    
    @staticmethod
    def process_queue():
        global QUEUE_COUNTER
        while True:
            if ENROLL_QUEUE:
                request_data = ENROLL_QUEUE.pop(0)
                course_id = request_data['course_id']
                student_id = request_data['student_id']
                
                # 获取锁
                if course_id not in course_locks:
                    course_locks[course_id] = threading.Lock()
                
                with course_locks[course_id]:
                    course = COURSES.get(course_id)
                    if not course:
                        request_data['status'] = 'failed'
                        request_data['reason'] = 'Course not found'
                        continue
                    
                    # 检查是否已选
                    if student_id in STUDENT_COURSES and course_id in STUDENT_COURSES[student_id]:
                        request_data['status'] = 'failed'
                        request_data['reason'] = 'Already enrolled'
                        continue
                    
                    # 检查容量
                    if course['enrolled'] < course['total']:
                        # 选课成功
                        course['enrolled'] += 1
                        if student_id not in STUDENT_COURSES:
                            STUDENT_COURSES[student_id] = []
                        STUDENT_COURSES[student_id].append(course_id)
                        request_data['status'] = 'success'
                        request_data['enrollment_time'] = datetime.now().isoformat()
                    else:
                        # 进入候补
                        course['waitlist'] += 1
                        if student_id not in STUDENT_COURSES:
                            STUDENT_COURSES[student_id] = []
                        STUDENT_COURSES[student_id].append(f"{course_id}_waitlist")
                        request_data['status'] = 'waitlisted'
                        request_data['waitlist_position'] = course['waitlist']
                
                # 存储结果
                request_data['processed_at'] = datetime.now().isoformat()
                student_id = request_data['student_id']
                if student_id not in STUDENT_COURSES:
                    STUDENT_COURSES[student_id] = []
                STUDENT_COURSES[student_id].append(f"result_{QUEUE_COUNTER}")
                QUEUE_COUNTER += 1
            
            time.sleep(0.1)

# 启动队列处理器
processor = threading.Thread(target=EnrollmentProcessor.process_queue, daemon=True)
processor.start()

@app.route('/')
def index():
    return render_template('course_selection.html')

@app.route('/api/courses')
def get_courses():
    return jsonify([
        {
            "id": k,
            "name": v["name"],
            "professor": v["professor"],
            "credits": v["credits"],
            "total": v["total"],
            "available": v["total"] - v["enrolled"],
            "enrolled": v["enrolled"],
            "waitlist": v["waitlist"]
        }
        for k, v in COURSES.items()
    ])

@app.route('/api/enroll', methods=['POST'])
def enroll_course():
    """选课接口"""
    data = request.json
    course_id = data.get('course_id')
    student_id = data.get('student_id', 'anonymous')
    
    # 验证课程
    if course_id not in COURSES:
        return jsonify({"success": False, "message": "课程不存在"})
    
    course = COURSES[course_id]
    available = course['total'] - course['enrolled']
    
    # 快速检查
    if available <= 0:
        return jsonify({
            "success": False, 
            "message": f"课程已满！已有人数 {course['enrolled']}，候补 {course['waitlist']} 人"
        })
    
    # 加入队列
    request_data = {
        "course_id": course_id,
        "student_id": student_id,
        "timestamp": datetime.now().isoformat(),
        "status": "pending"
    }
    ENROLL_QUEUE.append(request_data)
    
    return jsonify({
        "success": True,
        "message": "选课请求已提交",
        "queue_position": len(ENROLL_QUEUE)
    })

@app.route('/api/my-courses/<student_id>')
def my_courses(student_id):
    """我的课程"""
    courses = STUDENT_COURSES.get(student_id, [])
    enrolled = []
    waitlisted = []
    
    for c in courses:
        if c.endswith('_waitlist'):
            course_id = c.replace('_waitlist', '')
            course = COURSES.get(course_id, {})
            waitlisted.append({
                "id": course_id,
                "name": course.get("name", ""),
                "status": "waitlisted"
            })
        elif c.startswith('result_'):
            continue
        else:
            course = COURSES.get(c, {})
            enrolled.append({
                "id": c,
                "name": course.get("name", ""),
                "status": "enrolled"
            })
    
    return jsonify({
        "enrolled": enrolled,
        "waitlisted": waitlisted
    })

@app.route('/api/stats')
def system_stats():
    """系统统计"""
    return jsonify({
        "queue_length": len(ENROLL_QUEUE),
        "courses": {k: v["enrolled"] for k, v in COURSES.items()},
        "total_students": len(STUDENT_COURSES)
    })

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
