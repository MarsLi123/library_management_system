from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from models import db, User, Book, BorrowRecord
from config import Config
from datetime import datetime, timedelta
import pandas as pd
import matplotlib.pyplot as plt
import os
import warnings
# 新增：导入pymysql并设置为MySQL驱动
import pymysql

pymysql.install_as_MySQLdb()

warnings.filterwarnings('ignore')

# 初始化Flask应用
app = Flask(__name__)
app.config.from_object(Config)

# 初始化数据库
db.init_app(app)

# 初始化登录管理器
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"  # 未登录时跳转的页面
login_manager.login_message = "请先登录后再操作！"
login_manager.login_message_category = "warning"


# 用户加载器（Flask-Login必需）
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ---------------------- 核心路由 ----------------------
# 1. 登录页面
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:  # 已登录则跳首页
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        # 校验参数
        if not username or not password:
            flash("用户名和密码不能为空！", "danger")
            return render_template("login.html")

        # 查询用户
        user = User.query.filter_by(username=username).first()
        if not user:
            flash("用户名不存在！", "danger")
            return render_template("login.html")

        # 密码验证（实际项目需用werkzeug.security加密）
        # 示例：from werkzeug.security import check_password_hash; check_password_hash(user.password, password)
        if user.password != password:
            flash("密码错误！", "danger")
            return render_template("login.html")

        # 登录用户
        login_user(user, remember=True, duration=timedelta(days=7))
        flash(f"欢迎 {username} 登录！", "success")
        return redirect(url_for("index"))

    return render_template("login.html")


# 2. 首页（修复datetime传递问题）
@app.route("/")
@login_required
def index():
    # 统计数据（首页展示）
    total_books = Book.query.count()
    available_books = Book.query.filter_by(status="available").count()
    borrowed_books = Book.query.filter_by(status="borrowed").count()
    total_users = User.query.count()

    # 计算当前时间并格式化（传递给模板）
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    return render_template(
        "index.html",
        user=current_user,
        total_books=total_books,
        available_books=available_books,
        borrowed_books=borrowed_books,
        total_users=total_users,
        current_time=current_time  # 新增：传递格式化后的当前时间
    )


# 3. 图书管理（入库+查询）
@app.route("/book/manage", methods=["GET", "POST"])
@login_required
def book_manage():
    # 图书入库（仅管理员）
    if request.method == "POST":
        if current_user.role != "admin":
            flash("仅管理员可执行图书入库操作！", "danger")
            return redirect(url_for("book_manage"))

        # 获取表单数据
        book_name = request.form.get("book_name", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()
        category = request.form.get("category", "").strip()
        stock = request.form.get("stock", "")

        # 校验参数
        if not book_name or not author or not isbn or not stock:
            flash("书名、作者、ISBN、库存不能为空！", "danger")
            return redirect(url_for("book_manage"))

        try:
            stock = int(stock)
            if stock <= 0:
                flash("库存必须为正整数！", "danger")
                return redirect(url_for("book_manage"))
        except ValueError:
            flash("库存必须为数字！", "danger")
            return redirect(url_for("book_manage"))

        # 检查ISBN是否重复
        if Book.query.filter_by(isbn=isbn).first():
            flash("该ISBN图书已存在！", "danger")
            return redirect(url_for("book_manage"))

        # 新增图书
        new_book = Book(
            book_name=book_name,
            author=author,
            isbn=isbn,
            category=category,
            stock=stock
        )
        db.session.add(new_book)
        db.session.commit()
        flash(f"《{book_name}》入库成功！", "success")

    # 图书查询（支持模糊搜索）
    keyword = request.args.get("keyword", "").strip()
    query = Book.query
    if keyword:
        query = query.filter(
            (Book.book_name.like(f"%{keyword}%")) |
            (Book.author.like(f"%{keyword}%")) |
            (Book.isbn.like(f"%{keyword}%")) |
            (Book.category.like(f"%{keyword}%"))
        )
    books = query.order_by(Book.add_time.desc()).all()

    return render_template("book_manage.html", books=books, keyword=keyword)


# 4. 图书借阅
@app.route("/book/borrow/<int:book_id>")
@login_required
def book_borrow(book_id):
    book = Book.query.get_or_404(book_id)

    # 校验图书状态
    if book.stock <= 0:
        flash("该图书库存不足，无法借阅！", "danger")
        return redirect(url_for("book_manage"))

    # 检查用户是否已借阅该图书（未归还）
    existing_record = BorrowRecord.query.filter_by(
        user_id=current_user.id,
        book_id=book_id,
        status="borrowed"
    ).first()
    if existing_record:
        flash("你已借阅该图书，未归还前无法再次借阅！", "danger")
        return redirect(url_for("book_manage"))

    # 创建借阅记录
    new_record = BorrowRecord(
        user_id=current_user.id,
        book_id=book_id
    )

    # 更新图书状态和库存
    book.stock -= 1
    if book.stock == 0:
        book.status = "borrowed"

    # 提交数据库
    db.session.add(new_record)
    db.session.commit()
    flash(f"《{book.book_name}》借阅成功！请按时归还。", "success")
    return redirect(url_for("book_manage"))


# 5. 图书归还
@app.route("/book/return/<int:record_id>")
@login_required
def book_return(record_id):
    record = BorrowRecord.query.get_or_404(record_id)

    # 校验权限（只能归还自己的借阅记录）
    if record.user_id != current_user.id:
        flash("无权操作他人的借阅记录！", "danger")
        return redirect(url_for("user_borrows"))

    # 校验状态（未归还才能操作）
    if record.status == "returned":
        flash("该图书已归还，无需重复操作！", "warning")
        return redirect(url_for("user_borrows"))

    # 更新借阅记录
    record.return_time = datetime.now()
    record.status = "returned"

    # 更新图书状态和库存
    book = Book.query.get(record.book_id)
    book.stock += 1
    book.status = "available"

    # 提交数据库
    db.session.commit()
    flash(f"《{book.book_name}》归还成功！", "success")
    return redirect(url_for("user_borrows"))


# 6. 个人借阅记录
@app.route("/user/borrows")
@login_required
def user_borrows():
    # 查询当前用户的所有借阅记录（按借阅时间倒序）
    records = BorrowRecord.query.filter_by(user_id=current_user.id).order_by(BorrowRecord.borrow_time.desc()).all()
    return render_template("user_borrows.html", records=records)


# 7. 借阅统计（仅管理员）
@app.route("/stats/borrow")
@login_required
def borrow_stats():
    if current_user.role != "admin":
        flash("仅管理员可查看统计数据！", "danger")
        return redirect(url_for("index"))

    # 统计近30天借阅量
    thirty_days_ago = datetime.now() - timedelta(days=30)
    records = BorrowRecord.query.filter(BorrowRecord.borrow_time >= thirty_days_ago).all()

    # 处理数据（无数据时返回空）
    if not records:
        flash("近30天暂无借阅数据！", "warning")
        return render_template("borrow_stats.html", img_url=None)

    # 转换为DataFrame并分组统计
    df = pd.DataFrame([
        (r.borrow_time.strftime("%Y-%m-%d"), 1)
        for r in records
    ], columns=["date", "count"])
    df_grouped = df.groupby("date").sum().reset_index()

    # 生成统计图表（保存到static目录）
    plt.rcParams['font.sans-serif'] = ['SimHei']  # 解决中文显示问题
    plt.rcParams['axes.unicode_minus'] = False

    plt.figure(figsize=(12, 5))
    plt.plot(df_grouped["date"], df_grouped["count"], marker="o", color="#2E86AB", linewidth=2)
    plt.fill_between(df_grouped["date"], df_grouped["count"], alpha=0.3, color="#A23B72")
    plt.xticks(rotation=45, ha='right')
    plt.title("近30天图书借阅量统计", fontsize=14, pad=20)
    plt.xlabel("日期", fontsize=12)
    plt.ylabel("借阅次数", fontsize=12)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    # 保存图片
    stats_img_dir = os.path.join(app.static_folder, "stats")
    os.makedirs(stats_img_dir, exist_ok=True)
    stats_img_path = os.path.join(stats_img_dir, "borrow_stats.png")

    # 删除旧图片（避免缓存）
    if os.path.exists(stats_img_path):
        os.remove(stats_img_path)
    plt.savefig(stats_img_path, dpi=100, bbox_inches='tight')
    plt.close()

    return render_template("borrow_stats.html", img_url="/static/stats/borrow_stats.png")


# 8. 用户管理（仅管理员）
@app.route("/user/manage", methods=["GET", "POST"])
@login_required
def user_manage():
    if current_user.role != "admin":
        flash("仅管理员可管理用户！", "danger")
        return redirect(url_for("index"))

    # 添加新用户
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        role = request.form.get("role", "user")

        # 校验参数
        if not username or not password:
            flash("用户名和密码不能为空！", "danger")
            return redirect(url_for("user_manage"))

        # 检查用户名是否重复
        if User.query.filter_by(username=username).first():
            flash("该用户名已存在！", "danger")
            return redirect(url_for("user_manage"))

        # 创建新用户
        new_user = User(
            username=username,
            password=password,  # 生产环境需加密
            role=role
        )
        db.session.add(new_user)
        db.session.commit()
        flash(f"用户「{username}」创建成功！", "success")

    # 查询所有用户
    users = User.query.order_by(User.create_time.desc()).all()
    return render_template("user_manage.html", users=users)


# 9. 退出登录
@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("已成功退出登录！", "success")
    return redirect(url_for("login"))


# 错误处理
@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def internal_server_error(e):
    return render_template("500.html"), 500


# 初始化数据库（适配MySQL：自动创建数据库+表+默认管理员）
def init_database():
    with app.app_context():
        # ========== 第一步：连接MySQL服务器，创建数据库 ==========
        try:
            # 连接MySQL服务器（不指定数据库）
            conn = pymysql.connect(
                host=Config.MYSQL_HOST,
                port=Config.MYSQL_PORT,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD,
                charset='utf8mb4'
            )
            cursor = conn.cursor()
            # 创建数据库（如果不存在）
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS {Config.MYSQL_DB} DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
            conn.commit()
            cursor.close()
            conn.close()
            print(f"✅ 数据库 {Config.MYSQL_DB} 创建成功（或已存在）")
        except Exception as e:
            print(f"❌ 创建数据库失败：{e}")
            return

        # ========== 第二步：创建数据表 ==========
        try:
            db.create_all()
            print("✅ 数据表创建成功")
        except Exception as e:
            print(f"❌ 创建数据表失败：{e}")
            return

        # ========== 第三步：添加默认管理员 ==========
        try:
            if not User.query.filter_by(username="admin").first():
                admin = User(
                    username="admin",
                    password="123456",  # 生产环境建议加密：generate_password_hash("123456")
                    role="admin"
                )
                db.session.add(admin)
                db.session.commit()
                print("✅ 默认管理员创建成功：用户名=admin，密码=123456")
            else:
                print("ℹ️ 默认管理员已存在，无需重复创建")
        except Exception as e:
            print(f"❌ 创建默认管理员失败：{e}")
            return


# 程序入口
if __name__ == "__main__":
    init_database()  # 初始化数据库（MySQL）
    app.run(debug=True, host="0.0.0.0", port=5000)