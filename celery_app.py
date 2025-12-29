from celery import Celery
from app import create_app
from app.config import Config

def make_celery(app_name=__name__):
    """Create Celery application"""
    app = create_app('production')
    
    celery = Celery(
        app_name,
        broker=app.config['REDIS_URL'],
        backend=app.config['REDIS_URL']
    )
    
    celery.conf.update(app.config)
    
    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)
    
    celery.Task = ContextTask
    return celery

celery = make_celery()

# Import tasks after celery is created
from app.tasks import face_training_tasks, attendance_tasks, email_tasks