import React from 'react';
import { useTheme } from '../context/ThemeContext';
import { Sun, Moon, Stethoscope } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

const Navbar = () => {
  const { darkMode, toggleDarkMode } = useTheme();
  const navigate = useNavigate();

  return (
    <header className="bg-white dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 px-4 lg:px-6 py-3">
      <div className="max-w-7xl mx-auto flex items-center justify-between gap-4">
        
        {/* Title & Logo */}
        <div className="flex items-center gap-3 cursor-pointer" onClick={() => navigate('/dashboard')}>
          <div className="w-9 h-9 rounded bg-teal-600 text-white flex items-center justify-center">
            <Stethoscope className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-bold text-sm lg:text-base text-slate-900 dark:text-slate-100 leading-tight">
              Diabetes Risk Prediction System
            </h1>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 font-medium">
              Biomedical Engineering Project
            </p>
          </div>
        </div>

        {/* Theme Toggle */}
        <div className="flex items-center gap-3 text-xs">
          <button
            onClick={toggleDarkMode}
            className="p-1.5 rounded border border-slate-300 dark:border-slate-600 bg-slate-50 dark:bg-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-100"
            title="Toggle Dark Mode"
          >
            {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
          </button>
        </div>

      </div>
    </header>
  );
};

export default Navbar;
