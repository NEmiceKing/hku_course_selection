"""
HKU Course Selection System - Browser Automation Version
类似大麦抢票技术，但用于合法选课
"""
import os
import time
import threading
from flask import Flask, render_template, request, jsonify
from datetime import datetime

app = Flask(__name__)

# 课程数据
COURSES = {
    "CS101": {"name": "Introduction to Computer Science", "professor": "Dr. Smith", "credits": 3, "total": 80, "enrolled": 45, "waitlist": 0},
    "CS201": {"name": "Data Structures and Algorithms", "professor": "Dr. Johnson", "credits": 3, "total": 60, "enrolled": 58, "waitlist": 2},
    "CS301": {"name": "Machine Learning", "professor": "Dr. Lee", "credits": 4, "total": 40, "enrolled": 40, "waitlist": 15},
    "MATH101": {"name": "Calculus I", "professor": "Prof. Wang", "credits": 4, "total": 100, "enrolled": 72, "waitlist": 0},
    "MATH201": {"name": "Linear Algebra", "professor": "Prof. Chen", "credits": 3, "total": 70, "enrolled": 35, "waitlist": 0},
    "ENG101": {"name": "Academic English", "professor": "Dr. Brown", "credits": 2, "total": 50, "enrolled": 20, "waitlist": 0},
}

# 学生选课记录
STUDENT_ENROLLMENTS = {}

# 自动刷新任务
REFRESH_TASKS = {}

def auto_refresh_course(course_id, student_id, interval=3):
    """自动刷新课程页面，检测是否有空位"""
    refresh_count = 0
    while True:
        if f"{course_id}_{student_id}" not in REFRESH_TASKS:
            break
            
        refresh_count += 1
        course = COURSES.get(course_id)
        
        if course and course['enrolled'] < course['total']:
            # 有空位了！通知
            break
        
        time.sleep(interval)

class AutoEnrollEngine:
    """自动选课引擎"""
    
    @staticmethod
    def start_monitoring(course_id, student_id, callback):
        """开始监控课程"""
        key = f"{course_id}_{student_id}"
        REFRESH_TASKS[key] = True
        
        # 后台启动监控线程
        thread = threading.Thread(
            target=AutoEnrollEngine._monitor_course,
            args=(course_id, student_id, callback)
        )
        thread.daemon = True
        thread.start()
    
    @staticmethod
    def _monitor_course(course_id, student_id, callback):
        """监控课程空位"""
        course = COURSES.get(course_id)
        
        while key := f"{course_id}_{student_id}" in REFRESH_TASKS:
            if not REFRESH_TASKS.get(key, False):
                break
                
            if course and course['enrolled'] < course['total']:
                # 有空位，触发回调
                callback({
                    'course_id': course_id,
                    'student_id': student_id,
                    'available': course['total'] - course['enrolled'],
                    'message': f'有空位了！剩余 {course["total"] - course["enrolled"]} 个名额'
                })
                break
            
            time.sleep(2)  # 每2秒检查一次
    
    @staticmethod
    def stop_monitoring(course_id, student_id):
        """停止监控"""
        key = f"{course_id}_{student_id}"
        REFRESH_TASKS[key] = False

@app.route('/')
def index():
    return render_template('course_auto.html')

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

@app.route('/api/monitor/start', methods=['POST'])
def start_monitor():
    """开始监控课程"""
    data = request.json
    course_id = data.get('course_id')
    student_id = data.get('student_id')
    
    if course_id not in COURSES:
        return jsonify({"success": False, "message": "课程不存在"})
    
    course = COURSES[course_id]
    if course['enrolled'] >= course['total']:
        # 课程已满，启动监控
        AutoEnrollEngine.start_monitoring(
            course_id, 
            student_id,
            lambda result: print(f"Course {result['course_id']} available!")
        )
        return jsonify({
            "success": True, 
            "message": f"已启动监控，有空位时会通知你",
            "monitoring": True
        })
    
    return jsonify({"success": True, "message": "课程还有空位，请尽快选课！"})

@app.route('/api/monitor/stop', methods=['POST'])
def stop_monitor():
    """停止监控"""
    data = request.json
    course_id = data.get('course_id')
    student_id = data.get('student_id')
    AutoEnrollEngine.stop_monitoring(course_id, student_id)
    return jsonify({"success": True})

@app.route('/api/enroll', methods=['POST'])
def enroll():
    """选课"""
    data = request.json
    course_id = data.get('course_id')
    student_id = data.get('student_id')
    
    course = COURSES.get(course_id)
    if not course:
        return jsonify({"success": False, "message": "课程不存在"})
    
    # 检查是否已满
    if course['enrolled'] >= course['total']:
        return jsonify({
            "success": False, 
            "message": f"课程已满！当前 {course['enrolled']}/{course['total']}，候补 {course['waitlist']} 人",
            "full": True
        })
    
    # 选课成功
    course['enrolled'] += 1
    
    # 记录学生选课
    if student_id not in STUDENT_ENROLLMENTS:
        STUDENT_ENROLLMENTS[student_id] = []
    STUDENT_ENROLLMENTS[student_id].append(course_id)
    
    return jsonify({
        "success": True,
        "message": f"选课成功！{course['name']}"
    })

@app.route('/api/my-courses/<student_id>')
def my_courses(student_id):
    courses = STUDENT_ENROLLMENTS.get(student_id, [])
    return jsonify({"courses": courses})

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
