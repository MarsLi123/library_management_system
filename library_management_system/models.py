from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

# 用户表（管理员+普通用户）
class User(db.Model, UserMixin):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), unique=True, nullable=False, comment='用户名')
    password = db.Column(db.String(100), nullable=False, comment='密码（实际需加密）')
    role = db.Column(db.String(20), default="user", comment='角色：admin/user')
    create_time = db.Column(db.DateTime, default=datetime.now, comment='创建时间')

# 图书表
class Book(db.Model):
    __tablename__ = 'book'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    book_name = db.Column(db.String(100), nullable=False, comment='书名')
    author = db.Column(db.String(50), nullable=False, comment='作者')
    isbn = db.Column(db.String(20), unique=True, nullable=False, comment='ISBN编号')
    category = db.Column(db.String(30), comment='图书分类')
    stock = db.Column(db.Integer, default=0, comment='库存数量')
    status = db.Column(db.String(20), default="available", comment='状态：available/borrowed')
    add_time = db.Column(db.DateTime, default=datetime.now, comment='入库时间')

# 借阅记录表
class BorrowRecord(db.Model):
    __tablename__ = 'borrow_record'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, comment='用户ID')
    book_id = db.Column(db.Integer, db.ForeignKey("book.id"), nullable=False, comment='图书ID')
    borrow_time = db.Column(db.DateTime, default=datetime.now, comment='借阅时间')
    return_time = db.Column(db.DateTime, nullable=True, comment='归还时间')
    status = db.Column(db.String(20), default="borrowed", comment='状态：borrowed/returned')

    # 关联查询（反向引用）
    user = db.relationship("User", backref=db.backref("borrows", lazy=True))
    book = db.relationship("Book", backref=db.backref("borrows", lazy=True))