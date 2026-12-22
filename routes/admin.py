# routes/admin.py
# Admin routes

from flask import Blueprint, render_template, current_app
from flask_login import login_required, current_user
from models import User, Rating

admin = Blueprint('admin', __name__, url_prefix='/admin')


@admin.route('/users')
@login_required
def users_list():
    """List all users (admin only)."""
    
    # Check if user is admin (user_id == 1 is typically admin)
    if current_user.id != 1:
        return "Unauthorized", 403
    
    users = User.query.all()
    
    return render_template('admin/users_list.html',
                          title='All Users',
                          users=users)